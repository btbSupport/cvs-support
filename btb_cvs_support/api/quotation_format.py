
import json
import re
from decimal import Decimal
from typing import Dict, List, Union
import frappe
import os
import pandas as pd
import numpy as np
from ..document.generator import *
from ..document.letter_head import build_template
from .btb_quotation import *


def decimal_serializer(obj):
    if isinstance(obj, Decimal):
        return str(round(obj,2))
    raise TypeError('Type not serializable + '+obj)
fti_cache ={}

QUOTATION_TEMPLATE = "../apps/btb_cvs_support/btb_cvs_support/document/templates/quotation_format_{code}.docx"

def _quotation_datasource(quote_name: str):
    qt_detail = get_quote_details(quote_name)
    models = populate_cart_item_model(quote_name,qt_detail["conversion_rate"])
    if(models == None): return None, None
    output = {"ci": {
        "cartItem": populate_cart_detail(models),
        "companyInfo": get_company_info()
    },
    "qt": qt_detail
    }
    return output, len(models)

def _quotation_kwargs(quote_name: str) -> Dict:
    return {"doc_type": "Quotation", "doc_name": quote_name,
            "file_name": "Quote_"+quote_name+".pdf", "addDigitalSignature": False}

def build_quotation_format(quote_name: str):
    """Render spec for the country Quotation Format (see generator.generate_or_queue)."""
    output, row_count = _quotation_datasource(quote_name)
    if(output == None): return None
    code = output["ci"]["companyInfo"]["code"]
    return {"template": QUOTATION_TEMPLATE.format(code=code.lower()), "datasource": output,
            "kwargs": _quotation_kwargs(quote_name), "row_count": row_count}

def build_quotation_format_with_letter_head(quote_name: str):
    """Render spec for the Quotation Format on the Quotation's Letter Head.

    Same data as build_quotation_format, rendered on the common
    quotation_format_letterhead.docx instead of the country template. Without a
    Letter Head it falls back to the country template. The Letter Head template is
    a temp file; generate_or_queue / run_fallback remove it ("cleanup").
    """
    output, row_count = _quotation_datasource(quote_name)
    if(output == None): return None
    code = output["ci"]["companyInfo"]["code"]
    file_path = QUOTATION_TEMPLATE.format(code=code.lower())
    lh_path = None
    letter_head = frappe.db.get_value("Quotation", quote_name, "letter_head")
    if(letter_head and frappe.db.exists("Letter Head", letter_head)):
        lh_path = build_template(letter_head, frappe.get_doc("Quotation", quote_name))
        file_path = lh_path
    return {"template": file_path, "datasource": output, "cleanup": lh_path,
            "kwargs": _quotation_kwargs(quote_name), "row_count": row_count,
            "response": output}

@frappe.whitelist()
def provide( quote_name: str):
    # OneDoc renders the PDF; when it can't (large quotes), it is made in the background.
    return generate_or_queue("btb_cvs_support.api.quotation_format.build_quotation_format",
                             {"quote_name": quote_name}, "Quotation", quote_name,
                             "Quote_"+quote_name+".pdf", frappe._("Quotation Format"))

@frappe.whitelist()
def provide_with_letter_head( quote_name: str):
    """Quotation Format with the header and footer of the Quotation's Letter Head."""
    return generate_or_queue("btb_cvs_support.api.quotation_format.build_quotation_format_with_letter_head",
                             {"quote_name": quote_name}, "Quotation", quote_name,
                             "Quote_"+quote_name+".pdf", frappe._("Quotation Format"))

def get_quote_details( quote_name: str) -> Dict:
    from frappe.utils import money_in_words
    sql = """ select currency,conversion_rate,docstatus,customer_name,address_display,in_words,contact_display,contact_designation,contact_mobile,contact_email,subject,project,name,terms,quotation_term_details,letter_details,standard_tc_details,grand_total,total_taxes_and_charges,net_total,discount_amount,additional_discount_percentage,total  from `tabQuotation` tqi where name = %(quote_name)s
    """
    items = frappe.db.sql(sql, {"quote_name": quote_name}, as_dict=1)
    item = items[0]
    item["water_mark"]=" "
    item["displayTotal"]=1
    contact_details = ""
    if(item['total_taxes_and_charges'] ==0 and item['additional_discount_percentage'] ==0): item["displayTotal"]=0
    if(item["docstatus"] != 1): item["water_mark"]="DRAFT"
    item["in_words"] = money_in_words(item['grand_total'], item['currency'])
    if("address_display" in item and item["address_display"] != None) : item["address_display"] = '<div style="font-family:Arial,Helvetica Neue,sans-serif;font-size: 12px !important;">'+item['address_display']+"</div>"
    if("contact_display" in item and item["contact_display"] != None) : contact_details = item["contact_display"]
    if("contact_designation" in item and item["contact_designation"] != None) : contact_details  = contact_details +", "+item['contact_designation']
    if("contact_mobile" in item and item["contact_mobile"] != None) : contact_details  = contact_details +", "+item['contact_mobile']
    if(contact_details!="") : item["contact_display"] = '<div style="font-family:Arial,Helvetica Neue,sans-serif;font-size: 12px !important;">'+contact_details+"</div>"
    item["grand_total"]=f"{(item['grand_total']):,.2f}"
    item["total_taxes_and_charges"]=f"{item['total_taxes_and_charges']:,.2f}"
    item["net_total"]=f"{item['net_total']:,.2f}"
    item["discount_amount"]=f"{item['discount_amount']:,.2f}"
    item["additional_discount_percentage"]=f"{item['additional_discount_percentage']:,.2f}"
    item["total"]=f"{item['total']:,.2f}"
    if("quotation_term_details" in item) :
        if(item["quotation_term_details"] != None):item["quotation_term_details"]='<div style="font-family:Arial,Helvetica Neue,sans-serif;font-size: 12px !important;">'+item["quotation_term_details"]+"</div>"
    else : item["quotation_term_details"] = ""
    if("standard_tc_details" in item ) :
        if(item["standard_tc_details"] != None):item["standard_tc_details"]='<div style="font-family:Arial,Helvetica Neue,sans-serif;font-size: 12px !important;">'+item["standard_tc_details"]+"</div>"
    else : item["standard_tc_details"] = ""
    if("terms" in item ) :
        if( item["terms"] != None):item["terms"]='<div style="font-family:Arial,Helvetica Neue,sans-serif;font-size: 12px !important;">'+item["terms"]+"</div>"
    else : item["terms"] = ""
    if("letter_details" in item ) :
        if( item["letter_details"] != None):item["letter_details"]='<div style="font-family:Arial,Helvetica Neue,sans-serif;font-size: 12px !important;">'+item["letter_details"]+"</div>"
    else : item["letter_details"] = ""
    item["userName"]=frappe.get_user().doc.full_name
    return item

def get_company_info() -> Dict:
    sql = f""" select tc.name,default_currency ,email,t.code  from tabCompany tc  join tabCountry t on tc.country = t.name
    """
    items = frappe.db.sql(sql, as_dict=1)
    return {
        "Email": items[0].email,
        "currency": items[0].default_currency,
        "name": items[0].name,
        "code": items[0].code
    }

def populate_product_family_map() -> Dict[str, 'ProductInfo']:
    base_path = os.path.dirname(__file__)  # Path to the current .py file
    file_path = os.path.join(base_path, 'quote_format_final.JSON')
    with open(file_path, 'r') as f:
        setting_json = json.load(f)
    return json.loads(json.dumps(setting_json))

class ProductInfo:
    def __init__( headerKey: str, header: Dict[str, str], detail: str, summary: str):
        headerKey = headerKey
        header = header
        detail = detail
        summary = summary

class ProductRootNode:
    def __init__(self, prd_name: str, prd_code: str):
        self.productCode = prd_code
        self.productName = prd_name
        self.productTotal = 0
        self.totalqty = 0
        self.items = {}

class ChildNode:
    def __init__(self):
        self.modelName = ""
        self.headers = []
        self.headersDisplay = []
        self.details = []
        self.summary = {}

class Display:
    def __init__( self,left, right):
        self.leftlabel = left["label"]
        self.rightlabel = right["label"]
        self.leftValue = left["value"] or "N/A"
        self.rightValue = right["value"] or "N/A"

def get_prefix( val: str) -> str:
    return val.zfill(6)

def get_key( features: Dict[str, Dict], key: str) -> str:
    return "-".join(str(features[k]["value"]) for k in key.split(",") if k in features)

def get_decimal( val) -> Decimal:
    try:
        return round(Decimal(str(val)),2)
    except:
        return Decimal(0)
@frappe.whitelist()
def populate_cart_detail(models) -> Dict[str, 'ProductRootNode']:
    # print('inside populate cart')
    output = {}
    product_family_map = populate_product_family_map()
    keys = {}
    child_keys = {}
    # print(models)
    for cart_model in models:
        product_code = get_key(cart_model, 'cartProductCode')
        product_key = get_key(cart_model, 'cartProductCode')
        sub_category = get_key(cart_model, 'subcategory')
        root_key = f"{product_code}-{sub_category}"
        if(product_code =='VCDR' and 'operator' in cart_model and cart_model['operator']['value'] == 'Motorized' ) : product_key = product_key+'-ACT'
        if(product_code =='VCDA' and 'damperOperator' in cart_model and cart_model['damperOperator']['value'] == 'Motorized' ) : product_key = product_key+'-ACT'
        if(product_code =='ULRD' and 'damperOperator' in cart_model and cart_model['damperOperator']['value'] != 'Quadrant' ) : product_key = product_key+'-ACT'

        if root_key not in keys:
            prefix = get_prefix(str(len(keys)))
            keys[root_key] = f"{prefix}{root_key}"
            output[keys[root_key]] = ProductRootNode(sub_category, product_code).__dict__

        prd_root_node = output[keys[root_key]]
        model_group_node = prd_root_node.get('items')
        group_key = get_key(cart_model, product_family_map[product_key]['headerKey'])

        if group_key not in child_keys:
            prefix = get_prefix(str(len(child_keys)))
            child_keys[group_key] = f"{prefix}{group_key}"
            c_node = ChildNode().__dict__
            c_node["modelName"] = get_key(cart_model, 'modelDescription')
            c_node["subcategory"] = get_key(cart_model, 'subcategory')
            c_node["headers"] = populate_header_values(cart_model, product_family_map[product_key]['header'])
            c_node["headersDisplay"] = populate_header_display(c_node.get("headers"))
            c_node["details"] = []
            c_node["summary"] = {}
            model_group_node[child_keys[group_key]] = c_node

        model_group_node[child_keys[group_key]]["details"].append(
            populate_detail(cart_model, product_family_map[product_key]['detail'])
        )
        model_group_node[child_keys[group_key]]["summary"] = populate_summary(
            cart_model,
            product_family_map[product_key]['summary'],
            model_group_node[child_keys[group_key]]["summary"]
        )
        prdTotal =  Decimal(re.sub(r'[^\d.]', '', str(prd_root_node["productTotal"]))) + Decimal(get_decimal(get_key(cart_model, 'cartAmount')))
        prdTotalQty =  Decimal(re.sub(r'[^\d.]', '', str(prd_root_node["totalqty"]))) + Decimal(get_decimal(get_key(cart_model, 'cartQty')))

        prd_root_node["productTotal"] = f"{prdTotal:,.2f}"
        prd_root_node["totalqty"] = f"{prdTotalQty:,.2f}"
        prd_root_node["items"] = model_group_node
    return output

def populate_header_values( features, header_map):
    output = []
    for label, field in header_map.items():
        val = str(populate_value(features, field))
        if(val == 'None' and fsl_value(features, field) == 'None'): pass  # FSL prints unselected options as 'None' (V4)
        elif(val == '' or val == None or val == 'None' or val == 'N/A - N/A'): val='N/A'
        output.append({"label": label, "value": val})
    return output

def populate_header_display( headers: List[Dict]) -> List['Display']:
    output = []
    for i in range(0, len(headers), 2):
        if i+1 < len(headers):
            output.append(Display(headers[i], headers[i+1]).__dict__)
    return output

def populate_detail( features, keys) -> Dict:
    """`key` copies that feature; `key:field` fills the template's `key` column from another feature (FRAD prints
    its 'W X H Dia' size as the row title: cartTitle:sizeDescription)."""
    out = {}
    for k in keys.split(","):
        name, _, source = k.partition(":")
        source = source or name
        if source in features:
            out[name] = features[source]["value"]
    return out

def populate_summary( features, keys, summ: Dict) -> Dict:
    for k in keys.split(","):
        if k in features:
            summ[k] = Decimal(re.sub(r'[^\d.]', '', summ.get(k, str(0)))) + get_decimal(features[k]["value"])
            summ[k] = f"{summ[k]:,.2f}"
    print('summ',summ)
    return summ
AXL_THICKNESS = ('frameThickness', 'bladeThickness', 'perfThickness', 'sleeveThickness')

def axl_value(features, formula: str):
    """Acoustic Louvers header values: thickness to 2 decimal places ('3.00 mm', '0.60 mm'), and the sleeve
    thickness only with an external sleeve. None = not handled here."""
    if(features.get('cartProductCode', {}).get('value') != 'AXL' or formula not in AXL_THICKNESS): return None
    if(formula == 'sleeveThickness' and features.get('externalSleeve', {}).get('value') != 'Yes'): return 'N/A'
    value = features.get(formula, {}).get('value')
    if(value in (None, '', 'None', 'NA')): return 'N/A'
    return populateThickness(value)

FSL_THICKNESS = ('frameThicknessCalc', 'bladeThicknessCalc')
FSL_STL_ONLY = ('flangeMounting', 'wallFrame')
FSL_AS_SELECTED = ('colorCoating', 'birdScreen', 'aluminiumFilter', 'packing', 'flangeMounting', 'wallFrame')

def fsl_value(features, formula: str):
    """Fixed & Sand Trap Louvers header values as the customer's V4 Quotation sheet shows them: thickness to 2 decimal
    places ('1.50 mm'), options as selected ('None'), flange / wall frame 'N/A' outside Sand Trap Louvers.
    None = not handled here."""
    if(features.get('cartProductCode', {}).get('value') != 'FSL'): return None
    value = features.get(formula, {}).get('value')
    if(formula in FSL_THICKNESS): return populateThickness(value)
    if(formula in FSL_STL_ONLY and features.get('subCategoryCode', {}).get('value') != 'STL'): return 'N/A'
    if(formula in FSL_AS_SELECTED): return 'None' if value in (None, '') else value
    return None

def populate_value( features, formula: str) -> Union[str, Decimal]:
    thicknessFields=['sleeveThickness','frameThickness','bladeThickness','doorThickness','transitionThickness','perfThickness','casingThickness','frameThicknessLookup','bladeThicknessLookup']
    actuatorFields=['actuatorBrand','actuatorPower','auxSwitch','actuatorMounting']
    axl = axl_value(features, formula)
    if(axl is not None): return axl
    fsl = fsl_value(features, formula)
    if(fsl is not None): return fsl
    if not formula.startswith("CONCAT"):
            # print('formula :',formula)
            if(formula =='specification' and 'productCategory' in features) :
                if('120' in features['productCategory']['value']) : return 'Fire Rated - 120 Min'
                if('240' in features['productCategory']['value']) : return 'Fire Rated - 240 Min'
                return 'Normal'
            if(formula =='linkTemperature' and 'storOrDtorOption' in features) :
                if(features['storOrDtorOption']['value']=='NA') : return 'N/A'
            if(formula =='transitionThickness' and 'transition' in features) :
                if(features['transition']['value']=='NA' or features['transition']['value']=='' or features['transition']['value']==None) : return 'N/A'
            if(formula =='bladeThicknessForQuotePrint' and 'bladeType' in features) :
                if(features['bladeType']['value']!='AF' or ('bladeThicknessForQuotePrint' in features and features['bladeThicknessForQuotePrint']['value'] == '')) :
                   return populateThickness(features['bladeThicknessLookup']['value'])
            if(formula =='sleeveThickness' and 'sleeveType' in features) :
                if(features['sleeveType']['value']=='Integral' and 'frameThickness' in features) :
                   return populateThickness(features['frameThickness']['value'])
            if(formula in thicknessFields and formula in features) :
                return populateThickness(features[formula]['value'])
            if(formula in actuatorFields and 'actuatorBrand' in features and (features['actuatorBrand']['value'] == 'NA' or features['actuatorBrand']['value'] == '' or features['actuatorBrand']['value'] == None)) :
                return 'N/A'
                # res = Decimal(str(features[formula]['value']))
                # if(res !=0 and res != '' and res != None) : return  f"{res:,.2f}"+' mm'
                # else :'NA'
            if(formula in features): 
                if(features[formula]['value'] == 'None' or features[formula]['value'] == 'NA'): return 'N/A'
                return features[formula]['value']
            return 'N/A'
    keys = exec(formula)
    print('keys - ',keys)
    # return "".join([features.get(k, {}).get("value", "") if "string" not in k else k.replace("string", "") for k in keys])
    return "".join([populate_value( features, k) if "string" not in k else k.replace("string", "") for k in keys])
def populateThickness(val):
    # an empty or reset field printed 'None' (the N/A branch had no return) or failed on Decimal('')
    try:
        res = Decimal(str(val))
    except Exception:
        return 'N/A'
    if(res !=0) : return  f"{res:,.2f}"+' mm'
    return 'N/A'

# def populate_value( features, formula: str) -> Union[str, Decimal]:
#     if not formula.startswith("CONCAT"):
#         return features.get(formula, {}).get("value", "")
#     keys = exec(formula)
#     return "".join([features.get(k, {}).get("value", "") if "string" not in k else k.replace("string", "") for k in keys])

def exec( formula) -> List[str]:
    match = re.search(r'CONCAT\((.*?)\)', formula)
    if match:
        return match.group(1).split(',')
    return []