from datetime import datetime
import json
import re
from typing import Dict
import os
from io import BytesIO
import frappe
import pandas as pd
from .btb_quotation import *
from ..document.generator import delete_existing_attachment
fti_cache ={}
subCategoryMap={}

class ProductInfo:
    def __init__( header="", total="", tableHeader="", detail=""):
        header = header
        total = total
        tableHeader = tableHeader
        detail = detail

@frappe.whitelist()
def populate_cart_detail( quote_name:str):
    qt = getQuoteById(quote_name)
    ciModels = populate_cart_item_model(quote_name,qt["conversion_rate"])
    if(ciModels == None): return None

    content = build_workbook(ciModels, qt)
    if(content == None): return None
    file_url = save_sheet("Quotation", quote_name, 'Production Sheet_'+quote_name+'.xlsx', content)
    return {"status": "Success", "file_url": file_url}

# ADR-0002 P4 - header row 2 of every layout has free cells after `Quote No.` (index 13)
OPR_NO_ROW = 1
OPR_NO_COL = 14

def build_workbook(ciModels, qt, opr_no: str = None):
    """The Production Sheet workbook as .xlsx bytes, or None when no cart item
    belongs to a family with a layout. `qt` gives the header values (company,
    project, name). With `opr_no` (OPR path only) an `OPR No.` cell is added
    after `Quote No.`; the layouts themselves are not changed."""
    # module-level map - clear it so two runs in the same worker process cannot
    # leak sub-category -> product-code entries into each other (ADR-0002 P7)
    subCategoryMap.clear()
    productFamilyMap = populate_product_family_map()
    models = populateProductMap(ciModels)

    sheets = []
    usedSheetNames = set()
    for subCat, features in models.items():
        productCode = subCategoryMap.get(subCat)
        if productCode not in productFamilyMap:
            continue
        detail = productFamilyMap[productCode]
        keys = detail.get('detail').split(',')
        items = []
        for det in populateHeader(qt, detail.get('header'), subCat):
            items.append(det.split('\t'))
        if(opr_no): add_opr_no(items, opr_no)
        totalKeys = detail.get('total').split(',')
        totalRow = populateTotal(totalKeys, features)
        detailRows = populateDetail(keys, features)
        if(detail.get('decimals') is not None):
            roundRows(detail, [totalRow], totalKeys)
            roundRows(detail, detailRows, ['#'] + keys)
        items.append(totalRow)
        items.append(detail.get('tableHeader').split(','))
        for det in detailRows:
            items.append(det)
        sheets.append((get_sheet_name(subCat, usedSheetNames), items))
    if(not sheets): return None

    # built in memory, so a failure here leaves the earlier sheet in place (ADR-0002 §4)
    buffer = BytesIO()
    with pd.ExcelWriter(buffer) as writer:
        for sheet_name, items in sheets:
            pd.DataFrame(items).to_excel(writer,sheet_name=sheet_name,index=False,header=False)
    return buffer.getvalue()

def roundRows(detail, rows, keys):
    """Layouts with "decimals" (AXL): numbers to that many decimal places. Whole numbers (counts, mm sizes) stay
    whole, the keys in "fixedDecimals" (thicknesses) always show the decimals, and the keys in "textKeys" are left
    as typed (tag ref, notes)."""
    places = int(detail.get('decimals'))
    fixed = set(filter(None, (detail.get('fixedDecimals') or '').split(',')))
    text = set(filter(None, (detail.get('textKeys') or '').split(',')))
    for row in rows:
        for i, key in enumerate(keys):
            if(i == 0 or i >= len(row) or key in text): continue
            row[i] = roundNumber(row[i], places, key in fixed)

def roundNumber(value, places, fixed=False):
    try:
        number = float(str(value).replace(',', ''))
    except ValueError:
        return value
    if(number != number or number in (float('inf'), float('-inf'))): return value
    number = round(number, places)
    if(not fixed and number == int(number)): return str(int(number))
    return f"{number:.{places}f}"

def add_opr_no(items, opr_no):
    row = items[OPR_NO_ROW]
    if(any(row[OPR_NO_COL:OPR_NO_COL+2])):
        frappe.throw(frappe._("The Production Sheet layout has no free cell for the OPR No."))
    row[OPR_NO_COL] = 'OPR No.'
    row[OPR_NO_COL+1] = opr_no

def save_sheet(doc_type: str, doc_name: str, file_name: str, content: bytes) -> str:
    """Attach the sheet, replacing the one generated before (ADR-0002 P5, P5a).

    The earlier attachment is removed before the new one is written: removing
    it afterwards could let File.on_trash delete a file the new row uses."""
    delete_existing_attachment(doc_type, doc_name, file_name)
    file_doc = frappe.get_doc({
        "doctype": "File",
        "file_name": file_name,
        "folder": "Home",
        "is_private": 1,
        "content": content,
        "attached_to_doctype": doc_type,
        "attached_to_name": doc_name,
    })
    file_doc.save()
    return file_doc.file_url

INVALID_SHEET_CHARS = re.compile(r"[\\/?*\[\]:]")

def get_sheet_name(subCat, usedNames):
    """Excel sheet names can't contain \\ / ? * [ ] :, can't start or end with
    an apostrophe, are at most 31 characters and must be unique (ignoring case).
    The full sub-category name is still shown in the sheet's header rows."""
    base = INVALID_SHEET_CHARS.sub("-", str(subCat or "")).strip("'").strip() or "Sheet"
    name = base[:31]
    n = 2
    while name.lower() in usedNames:
        suffix = f" ({n})"
        name = base[:31 - len(suffix)].rstrip("'") + suffix
        n += 1
    usedNames.add(name.lower())
    return name

def populateHeader( qt, header, subCat):
    replacements = {
        '${compName}': qt['company'],
        '${project}': qt['project'],
        '${curUser}': 'Current User', 
        '${qNo}': qt['name'],
        '${subCat}': subCat,
        '${date}': datetime.now().strftime('%Y-%m-%d')
    }
    header = header.replace(',', '\t')
    for key, value in replacements.items():
        if(value == None) : value =''
        header = header.replace(key, value)
    return header.split('\n')

def populateTotal( keys, features):
    row = []
    for i, key in enumerate(keys):
        if i == 0 or key == '':
            row.append(key)
        else:
            row.append(str(getSUM(key, features)))
    return row

def getSUM( key, features):
    total = 0
    for ft in features:
        val = populateValue(ft, key)
        if val == '-':
            continue
        total += float(val)
    return total

def populateDetail( keys, features):
    output = []
    for i, ft in enumerate(features):
        row = [str(i + 1)]
        for key in keys:
            row.append(str(populateValue(ft, key)))
        output.append(row)
    return output

def populateValue( features, formula):
    if not formula.startswith(('MUL(', 'SUM(', 'SUB(', 'DIV(')):
        return getValue(features, formula)
    result = None
    print("formula : ",formula)
    for k in execFormula(formula):
        val = str(getValue(features, k))
        print("formula k : ",k)
        print("formula val: ",val)
        if val == '-':
            val = '0'
        val = float(val)
        if result is None:
            result = val
        else:
            if formula.startswith('MUL('):
                result *= val
            elif formula.startswith('SUM('):
                result += val
            elif formula.startswith('SUB('):
                result -= val
            elif formula.startswith('DIV('):
                if(val != 0):
                    result /= val
    print("formula result: ",result)
    return result

def execFormula( formulae):
    if formulae.startswith('MUL('):
        pattern = r'MUL\((.*)\)'
        splitstring = ' x '
    elif formulae.startswith('SUM('):
        pattern = r'SUM\((.*)\)'
        splitstring = r' + '
    elif formulae.startswith('SUB('):
        pattern = r'SUB\((.*)\)'
        splitstring = r' - '
    elif formulae.startswith('DIV('):
        pattern = r'DIV\((.*)\)'
        splitstring = r' / '
    else:
        return []
    match = re.search(pattern, formulae)
    return match.group(1).split(splitstring) if match else []

def axlNumber(features, key):
    try:
        return float(features[key]['value'])
    except (KeyError, TypeError, ValueError):
        return 0.0

def axlValue(features, key):
    """Acoustic Louvers columns that combine fields (customer's V4 Production Sheet); None = not an AXL key."""
    value = lambda k: features[k]['value'] if k in features and features[k]['value'] not in (None, '') else ''
    if(key == 'axlSectionCutSize'):
        return f"{round(axlNumber(features, 'widthY'))} x {round(axlNumber(features, 'heightX'))}"
    if(key == 'axlExternalSleeve'):
        if(value('externalSleeve') != 'Yes'): return 'No'
        return f"{value('sleeveLength')} x {roundNumber(value('sleeveThickness'), 2, True)}mm"
    if(key == 'axlConnection'):
        if(value('connection') in ('', 'None')): return 'None'
        return f"{value('connection')} {value('flangeAngleSize')}mm"
    if(key == 'axlInfillArea'):
        area = sum(axlNumber(features, k) for k in ('topPanelInsulationArea', 'bladeInsulationArea', 'bottomPanelInsulationArea'))
        return area * axlNumber(features, 'cartQty')
    if(key == 'axlFlangeAngleLength'):
        return (axlNumber(features, 'flangeLength') + axlNumber(features, 'angleLength')) * axlNumber(features, 'cartQty')
    return None

FSL_NONE_FIELDS = {'fslBirdScreen': 'birdScreen', 'fslAluminiumFilter': 'aluminiumFilter', 'fslMsVertical': 'msVertical',
                   'fslMsHorizontal': 'msHorizontal', 'fslColorCoating': 'colorCoating', 'fslPacking': 'packing'}

def fslValue(features, key):
    """Fixed & Sand Trap Louvers columns as the customer's V4 Production Sheet shows them; None = not an FSL key."""
    value = lambda k: features[k]['value'] if k in features and features[k]['value'] not in (None, '') else ''
    formed = value('construction') == 'Formed'
    stl = value('subCategoryCode') == 'STL'
    if(key == 'fslFrameType'): return value('frameType')  # 'frameType' alone is the CFD damper frame
    if(key == 'fslSlitTopBottom'): return value('frameSlitTopBottom') if formed else '-'
    if(key == 'fslSlitSides'): return value('frameSlitSides') if formed else '-'
    if(key == 'fslBladeSlit'): return value('bladeSlit') if formed else '-'
    # the formed frame is sheet (area); an extruded frame is weighed per profile
    if(key == 'fslFrameArea'): return axlNumber(features, 'frameArea') * axlNumber(features, 'cartQty') if formed else 0
    if(key == 'fslMeshMaterial'):
        return '-' if value('birdScreen') in ('', 'None') else value('materialCalc')
    if(key == 'fslFlangeMounting'): return (value('flangeMounting') or 'None') if stl else 'N/A'
    if(key == 'fslWallFrame'): return (value('wallFrame') or 'None') if stl else 'N/A'
    if(key in FSL_NONE_FIELDS): return value(FSL_NONE_FIELDS[key]) or 'None'
    return None

def getValue( features, key):
    if(key.startswith('axl')):
        axl = axlValue(features, key)
        if(axl is not None): return axl
    if(key.startswith('fsl')):
        fsl = fslValue(features, key)
        if(fsl is not None): return fsl
    if(key =='damperType'):
        if(str(features['modelNo']['value']).startswith('FDD')): return 'Dynamic'
        return 'Static'
    if(key =='frameType'):
        modelNo = ''
        if('modelDescription' in features):
            modelNo = features['modelDescription']['value'].split(' ')[0]
        if( str(modelNo).endswith('-I')): return 'Integral'
        if( str(modelNo).find('-SL-') != -1): return 'Slim Line'
        return 'Double T'
    if(key =='damperHeightTypeBC'):
        if('type' in features and (features['type']['value'] == 'TypeB' or features['type']['value'] == 'TypeC')):
            return features['damperHeight']['value']
        return ''
    if(key =='modelNoSplit'):
        output = ''
        if('modelName' in features):
            return features['modelName']['value'].split(' ')[0]
        if('modelDescription' in features):
            return features['modelDescription']['value'].split(' ')[0]
        return output
    if(key =='fuseLinkConcat') :
        output = ''
        if('storOrDtorOption' in features):
            output += features['storOrDtorOption']['value']
        if('linkTemperature' in features):
            output += ' '+features['linkTemperature']['value']
        return output
    if(key =='fusibleLinkTempConcat') :
        output = ''
        if('fusibleLinkTemp' in features):
            output += features['fusibleLinkTemp']['value']
        if('linkType' in features):
            output += features['linkType']['value']
        return output
    if(key =='microSwitch') :
        output = ''
        noOfSections = 0
        qty = 0
        if('noofSections' in features):
            noOfSections = Decimal(features['noofSections']['value'])
        # ADR-0002 P7 - this compared noofSections with 'Yes', so the count was always 0
        if('limitSwitchRequired' in features and features['limitSwitchRequired']['value'] == 'Yes'):
            qty = Decimal(features['cartQty']['value'])
        return str((noOfSections*qty))
    if(key =='4Inch' or key =='5Inch' or key =='6Inch' or key =='7Inch' or key =='TotalBlades'):
        output = 0
        if(key =='TotalBlades' or ('bladeInch1' in features and features['bladeInch1'] != None and features['bladeInch1']['value'] != None and features['bladeInch1']['value']+'Inch' == key)):
            output += Decimal(features['noOfBladesPerSection1']['value'])
        
        if(key =='TotalBlades' or ('bladeInch2' in features and features['bladeInch2'] != None and features['bladeInch2']['value'] != None and features['bladeInch2']['value']+'Inch' == key)):
            output += Decimal(features['noOfBladesPerSection2']['value'])
        return output
    if(key =='actModelConcat1') :
        output = ''
        if('actModel1' in features and features['actModel1'] != None and features['actModel1']['value'] != None ):
             output += features['actModel1']['value']
        if('actuatorTorqueSize' in features and 'actModel2' in features  and features['actModel2'] != None and features['actModel2']['value'] != None and features['actuatorTorqueSize']['value'] != 'Optimize'):
             output += ' '+features['actModel2']['value']
        return output
    if(key =='actModelConcat2') :
        output = ''
        if('actModel2' in features and 'actuatorTorqueSize' in features and features['actModel2'] != None and features['actModel2']['value'] != None and features['actuatorTorqueSize']['value'] == 'Optimize'):
            output += features['actModel2']['value']
        return output
    if(key =='bladeLengthMeter' and 'bladeLength' in features)  :      
            return (Decimal(features['bladeLength']['value']))/1000 
    if(key =='bladeSealLength' and 'bladeSeal' in features)  :
            val = (Decimal(features['bladeSeal']['value']))
            if('leakageClass' in features and features['leakageClass']['value']=='Class I')  :
                val = val/2
            return val
    if(key =='bladeSealLengthQty' and 'noofSections' in features)  :
            val = (Decimal(features['noofSections']['value']))
            if('leakageClass' in features and features['leakageClass']['value']=='Class I')  :
                val = val*2
            return val
    if(key =='actuatorBrandVCD' and 'actuatorBrand' in features ) : return getActuatorDetail(features,features['actuatorBrand']['value'])
    if(key =='auxSwitchVCD' and 'auxSwitch' in features ) : return getActuatorDetail(features,features['auxSwitch']['value'])
    if(key =='powerSupplyVCD' and 'powerSupply' in features ) : return getActuatorDetail(features,features['powerSupply']['value'])
    if(key =='actuatorAuxSwitchVCD' and 'actuatorAuxSwitch' in features ) : return getActuatorDetail(features,features['actuatorAuxSwitch']['value'])
    if(key =='actuatorPowerSupplyVCD' and 'actuatorPowerSupply' in features ) : return getActuatorDetail(features,features['actuatorPowerSupply']['value'])
    if(key =='actuatorTypeVCD' and 'actuatorType' in features ) : return getActuatorDetail(features,features['actuatorType']['value'])
    if(key =='actuatorControlsVCD' and 'actuatorControls' in features ) : return getActuatorDetail(features,features['actuatorControls']['value'])
    if(key =='feedbackVCD' and 'feedback' in features ) : return getActuatorDetail(features,features['feedback']['value'])
    if(key =='actuatorMountingVCD' and 'actuatorMounting' in features ) : return getActuatorDetail(features,features['actuatorMounting']['value'])
    if(key =='actuatorModelVCD' and 'actuatorModel' in features ) : return getActuatorDetail(features,features['actuatorModel']['value'])
    if(key =='applyJackShaftingVCD' and 'applyJackShafting' in features ) : return getActuatorDetail(features,features['applyJackShafting']['value'])
                          
    if key in features:
        return features[key]['value']
    if(key.isnumeric()):
        return float(key)
    return '-'
def getActuatorDetail(features,val):
     if('damperOperator' in features and features['damperOperator']['value'] == 'Motorized')  :
         return val
     if('operator' in features and features['operator']['value'] == 'Motorized')  :
         return val
     return '-'
def populateProductMap(models):
    output = {}
    for cartModel in models:
        productCode = getKey(cartModel, 'cartProductCode')
        subCategory = getKey(cartModel, 'subcategory')
        subCategoryMap[subCategory] = productCode
        if subCategory not in output:
            output[subCategory] = []
        output[subCategory].append(cartModel)
    return output

def getKey( features, key):
    keys = key.split(',')
    output = [str(features[k]['value']) for k in keys if k in features]
    return '-'.join(output)


def populate_product_family_map() -> Dict[str, 'ProductInfo']:
    base_path = os.path.dirname(__file__)
    file_path = os.path.join(base_path, 'productionsheet_format.JSON')
    with open(file_path, 'r') as f:
        setting_json = json.load(f)
    return json.loads(json.dumps(setting_json))
