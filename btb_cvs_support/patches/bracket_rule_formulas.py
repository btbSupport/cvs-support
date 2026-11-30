"""Configurator rules: put every comparison in its own brackets (decided 2026-11-30, bracket grill Q1-Q7).

The OneCPQ configurator (ng.oneerp.ca) evaluates && || < > <= >= == != at ONE precedence level, left to right,
with JavaScript semantics. So `a || x < 1 || x > 9` runs as `((a || x) < 1 || x) > 9`. The FRAD door size
check therefore never fired below the model minimum (RAPB 50 x 10 was accepted without an error).

This patch rewrites 16 rule texts, the readable `constraint` and the compiled `formula` alike:
- behaviour changes on purpose: FRAD IMC00012/IMC00013 (door W/H outside the model's limits, now also below the
  minimum and blank), FRAD IMC00016 (round transition thickness missing), CFD action 4627 (SS304L now gets the SS
  density factor, as SS316L does; lines already saved keep their density, Q3), Round VCD rule 1105 (frame depth
  150..diameter for Balancing / Seal Stop dampers: text fixed and turned on, i.e. result 1 and its error action
  active on every site; it was switched off in different ways per site, Q5);
- same results as today, only bracketed (checked with an engine-order parser and random inputs): AD 1130
  (missing ')'), FRAD IMC00014, AD IMC39116/IMC39117 and action 5539, RVCD 1099, CFD 994 and actions 4651,
  BUN5 895 and actions 4370/4371.
A text is changed only when it still reads as one of the known old versions (whitespace ignored); a text that
already reads as the new version is left alone; any other text stops the patch. Carts are not changed.
Safe to run again.
"""

import re

import frappe

C, A = "BtbImplementationConstraint", "BtbImplementationConstraintAction"

# (doctype, name, bundle for a rule / rule for an action, [known old (constraint, formula)], new (constraint, formula))
ITEMS = [
	# FRAD door width limits: min and blank checks never fired
	('BtbImplementationConstraint', 'IMC00012', 'BUN11',
		[("COUNT(model) > 0 && (ISNULLORBLANK(doorWidthWi) || NUMBER(doorWidthWi) < CFLOAT(OBJECTATTRIBUTEF(model,'min_width')) || NUMBER(doorWidthWi) > CFLOAT(OBJECTATTRIBUTEF(model,'max_single_section_width')))", "COUNT(model) > 0 && (ISNULLORBLANK(doorWidthWi) || NUMBER(doorWidthWi) < CFLOAT(OBJECTATTRIBUTEF(model,'min_width')) || NUMBER(doorWidthWi) > CFLOAT(OBJECTATTRIBUTEF(model,'max_single_section_width')))")],
		("(COUNT(model) > 0) && (ISNULLORBLANK(doorWidthWi) || (NUMBER(doorWidthWi) < CFLOAT(OBJECTATTRIBUTEF(model,'min_width'))) || (NUMBER(doorWidthWi) > CFLOAT(OBJECTATTRIBUTEF(model,'max_single_section_width'))))",
		 "(COUNT(model) > 0) && (ISNULLORBLANK(doorWidthWi) || (NUMBER(doorWidthWi) < CFLOAT(OBJECTATTRIBUTEF(model,'min_width'))) || (NUMBER(doorWidthWi) > CFLOAT(OBJECTATTRIBUTEF(model,'max_single_section_width'))))")),
	# FRAD door height limits: min and blank checks never fired
	('BtbImplementationConstraint', 'IMC00013', 'BUN11',
		[("COUNT(model) > 0 && (ISNULLORBLANK(doorHeightHi) || NUMBER(doorHeightHi) < CFLOAT(OBJECTATTRIBUTEF(model,'min_height')) || NUMBER(doorHeightHi) > CFLOAT(OBJECTATTRIBUTEF(model,'max_single_section_height')))", "COUNT(model) > 0 && (ISNULLORBLANK(doorHeightHi) || NUMBER(doorHeightHi) < CFLOAT(OBJECTATTRIBUTEF(model,'min_height')) || NUMBER(doorHeightHi) > CFLOAT(OBJECTATTRIBUTEF(model,'max_single_section_height')))")],
		("(COUNT(model) > 0) && (ISNULLORBLANK(doorHeightHi) || (NUMBER(doorHeightHi) < CFLOAT(OBJECTATTRIBUTEF(model,'min_height'))) || (NUMBER(doorHeightHi) > CFLOAT(OBJECTATTRIBUTEF(model,'max_single_section_height'))))",
		 "(COUNT(model) > 0) && (ISNULLORBLANK(doorHeightHi) || (NUMBER(doorHeightHi) < CFLOAT(OBJECTATTRIBUTEF(model,'min_height'))) || (NUMBER(doorHeightHi) > CFLOAT(OBJECTATTRIBUTEF(model,'max_single_section_height'))))")),
	# FRAD round transition: no error when thickness missing
	('BtbImplementationConstraint', 'IMC00016', 'BUN11',
		[("CONTAINS(roundTransition,'$[Yes]') && (COUNT(transitionThickness) == 0 || NUMBER(ductDiameterDi) <= 0)", "CONTAINS(roundTransition,'$[FTV245]') && (COUNT(transitionThickness) == 0 || NUMBER(ductDiameterDi) <= 0)")],
		("CONTAINS(roundTransition,'$[Yes]') && ((COUNT(transitionThickness) == 0) || (NUMBER(ductDiameterDi) <= 0))",
		 "CONTAINS(roundTransition,'$[FTV245]') && ((COUNT(transitionThickness) == 0) || (NUMBER(ductDiameterDi) <= 0))")),
	# CFD density: SS304L got GI density 7.85
	('BtbImplementationConstraintAction', '4627', '954',
		[(" IIF((SELECTEDVALUE(materialType)=='SS304L' || SELECTEDVALUE(materialType)=='SS316L'),\n     CFLOAT(OBJECTATTRIBUTEV(countryWiseCost,'$[SS Density Factor]','cost')),\n     CFLOAT(OBJECTATTRIBUTEV(countryWiseCost,'$[GI Density Factor]','cost'))\n )", " IIF((SELECTEDVALUE(materialType)=='SS304L' || SELECTEDVALUE(materialType)=='SS316L'),\n     CFLOAT(OBJECTATTRIBUTEV(countryWiseCost,'$[FTO786]','cost')),\n     CFLOAT(OBJECTATTRIBUTEV(countryWiseCost,'$[FTO787]','cost'))\n )")],
		(" IIF(((SELECTEDVALUE(materialType)=='SS304L') || (SELECTEDVALUE(materialType)=='SS316L')),\n     CFLOAT(OBJECTATTRIBUTEV(countryWiseCost,'$[SS Density Factor]','cost')),\n     CFLOAT(OBJECTATTRIBUTEV(countryWiseCost,'$[GI Density Factor]','cost'))\n )",
		 " IIF(((SELECTEDVALUE(materialType)=='SS304L') || (SELECTEDVALUE(materialType)=='SS316L')),\n     CFLOAT(OBJECTATTRIBUTEV(countryWiseCost,'$[FTO786]','cost')),\n     CFLOAT(OBJECTATTRIBUTEV(countryWiseCost,'$[FTO787]','cost'))\n )")),
	# Round VCD frame depth 150..diameter: turned on (result 1, error active)
	('BtbImplementationConstraint', '1105', 'BUN9',
		[("((NUMBER(frameDepth) < 150) || (NUMBER(frameDepth) > NUMBER(diameter)) && CONTAINS(subcategory,'$[Round Balancing Damper]','$[Round Seal Stop Damper]')", "((NUMBER(frameDepth) < 150) || (NUMBER(frameDepth) > NUMBER(diameter)) && CONTAINS(subcategory,'$[FTV791]','$[FTV792]')"), ("((NUMBER(frameDepth) < 150) || (NUMBER(frameDepth) > number(diameter)) && CONTAINS(subcategory,'$[Round Balancing Damper]','$[Round Seal Stop Damper]')", "((NUMBER(frameDepth) < 150) || (NUMBER(frameDepth) > number(diameter)) && CONTAINS(subcategory,'$[FTV791]','$[FTV792]')"), ("((NUMBER(frameDepth) < 150) || (NUMBER(frameDepth) > number(diameter))) && CONTAINS(subcategory,'$[Round Balancing Damper]','$[Round Seal Stop Damper]')", "((NUMBER(frameDepth) < 150) || (NUMBER(frameDepth) > number(diameter))) && CONTAINS(subcategory,'$[FTV791]','$[FTV792]')")],
		("((NUMBER(frameDepth) < 150) || (NUMBER(frameDepth) > NUMBER(diameter))) && CONTAINS(subcategory,'$[Round Balancing Damper]','$[Round Seal Stop Damper]')",
		 "((NUMBER(frameDepth) < 150) || (NUMBER(frameDepth) > NUMBER(diameter))) && CONTAINS(subcategory,'$[FTV791]','$[FTV792]')")),
	# AD: missing ')' (works today)
	('BtbImplementationConstraint', '1130', 'BUN10',
		[("ISCHANGED(model) && NOT(CONTAINS(model,'$[AD-200]','$[AD-205]')", "ISCHANGED(model) && NOT(CONTAINS(model,'$[FTV811]','$[FTV822]')")],
		("ISCHANGED(model) && NOT(CONTAINS(model,'$[AD-200]','$[AD-205]'))",
		 "ISCHANGED(model) && NOT(CONTAINS(model,'$[FTV811]','$[FTV822]'))")),
	# same result as today
	('BtbImplementationConstraint', 'IMC00014', 'BUN11',
		[("COUNT(model) > 0 && NOT(CONTAINS(model,'$[RAPW]')) && COUNT(frameDepthSelect) == 0", "COUNT(model) > 0 && NOT(CONTAINS(model,'$[FTI00003]')) && COUNT(frameDepthSelect) == 0")],
		("(COUNT(model) > 0) && NOT(CONTAINS(model,'$[RAPW]')) && (COUNT(frameDepthSelect) == 0)",
		 "(COUNT(model) > 0) && NOT(CONTAINS(model,'$[FTI00003]')) && (COUNT(frameDepthSelect) == 0)")),
	# same result as today
	('BtbImplementationConstraint', 'IMC39116', 'BUN10',
		[('ISNULLORBLANK(doorWidthWi)\n||\nNUMBER(doorWidthWi) > 600\n||\nNUMBER(doorWidthWi) < 150', 'ISNULLORBLANK(doorWidthWi)\n||\nNUMBER(doorWidthWi) > 600\n||\nNUMBER(doorWidthWi) < 150')],
		('ISNULLORBLANK(doorWidthWi)\n||\n(NUMBER(doorWidthWi) > 600)\n||\n(NUMBER(doorWidthWi) < 150)',
		 'ISNULLORBLANK(doorWidthWi)\n||\n(NUMBER(doorWidthWi) > 600)\n||\n(NUMBER(doorWidthWi) < 150)')),
	# same result as today
	('BtbImplementationConstraint', 'IMC39117', 'BUN10',
		[('ISNULLORBLANK(doorHeightHi)\n||\nNUMBER(doorHeightHi) > 600\n||\nNUMBER(doorHeightHi) < 150', 'ISNULLORBLANK(doorHeightHi)\n||\nNUMBER(doorHeightHi) > 600\n||\nNUMBER(doorHeightHi) < 150')],
		('ISNULLORBLANK(doorHeightHi)\n||\n(NUMBER(doorHeightHi) > 600)\n||\n(NUMBER(doorHeightHi) < 150)',
		 'ISNULLORBLANK(doorHeightHi)\n||\n(NUMBER(doorHeightHi) > 600)\n||\n(NUMBER(doorHeightHi) < 150)')),
	# same result as today
	('BtbImplementationConstraint', '1099', 'BUN9',
		[('(NUMBER(diameter)>0 && COUNT(subcategory) > 0 )|| (\tISCHANGED(actuatorBrand) || ISCHANGED(actuatorType) || ISCHANGED(actuatorControls) || ISCHANGED(actuatorAuxSwitch) || ISCHANGED(actuatorPowerSupply) || ISCHANGED(actuatorFeedback))', '(NUMBER(diameter)>0 && COUNT(subcategory) > 0 )|| (\tISCHANGED(actuatorBrand) || ISCHANGED(actuatorType) || ISCHANGED(actuatorControls) || ISCHANGED(actuatorAuxSwitch) || ISCHANGED(actuatorPowerSupply) || ISCHANGED(actuatorFeedback))')],
		('((NUMBER(diameter)>0) && (COUNT(subcategory) > 0) )|| (\tISCHANGED(actuatorBrand) || ISCHANGED(actuatorType) || ISCHANGED(actuatorControls) || ISCHANGED(actuatorAuxSwitch) || ISCHANGED(actuatorPowerSupply) || ISCHANGED(actuatorFeedback))',
		 '((NUMBER(diameter)>0) && (COUNT(subcategory) > 0) )|| (\tISCHANGED(actuatorBrand) || ISCHANGED(actuatorType) || ISCHANGED(actuatorControls) || ISCHANGED(actuatorAuxSwitch) || ISCHANGED(actuatorPowerSupply) || ISCHANGED(actuatorFeedback))')),
	# same result as today
	('BtbImplementationConstraint', '994', 'BUN7',
		[("(CONTAINS(sleeveType,'$[Integral]')) && (COUNT(sleeveSelection) == 0) \n||\n(CONTAINS(sleeveRequired,'$[Yes]')) && (COUNT(sleeveSelection) == 0)", "(CONTAINS(sleeveType,'$[FTV70]')) && (COUNT(sleeveSelection) == 0) \n||\n(CONTAINS(sleeveRequired,'$[FTV61]')) && (COUNT(sleeveSelection) == 0)")],
		("((CONTAINS(sleeveType,'$[Integral]')) && (COUNT(sleeveSelection) == 0)) \n||\n((CONTAINS(sleeveRequired,'$[Yes]')) && (COUNT(sleeveSelection) == 0))",
		 "((CONTAINS(sleeveType,'$[FTV70]')) && (COUNT(sleeveSelection) == 0)) \n||\n((CONTAINS(sleeveRequired,'$[FTV61]')) && (COUNT(sleeveSelection) == 0))")),
	# same result as today
	('BtbImplementationConstraint', '895', 'BUN5',
		[("(\n(CONTAINS(actuatorMounting,'$[External-Left]','$[External-Right]')) \n&& (ISCHANGED(actuatorMounting)))\n|| \n((SELECTEDVALUE(sleeveRequired)=='Yes' ) \n&& (ISCHANGED(sleeveRequired)))\n&& NOT(ISIMPORT())", "(\n(CONTAINS(actuatorMounting,'$[FTV419]','$[FTV233]')) \n&& (ISCHANGED(actuatorMounting)))\n|| \n((SELECTEDVALUE(sleeveRequired)=='Yes' ) \n&& (ISCHANGED(sleeveRequired)))\n&& NOT(ISIMPORT())")],
		("((\n(CONTAINS(actuatorMounting,'$[External-Left]','$[External-Right]')) \n&& (ISCHANGED(actuatorMounting)))\n|| \n((SELECTEDVALUE(sleeveRequired)=='Yes' ) \n&& (ISCHANGED(sleeveRequired))))\n&& NOT(ISIMPORT())",
		 "((\n(CONTAINS(actuatorMounting,'$[FTV419]','$[FTV233]')) \n&& (ISCHANGED(actuatorMounting)))\n|| \n((SELECTEDVALUE(sleeveRequired)=='Yes' ) \n&& (ISCHANGED(sleeveRequired))))\n&& NOT(ISIMPORT())")),
	# same result as today
	('BtbImplementationConstraintAction', '4370', '871',
		[("IIF((SELECTEDVALUE(applyJackShafting)=='No' || SELECTEDVALUE(actuatorTorqueSize)!='Optimize'),0,\nEVALUATE(\n'var output = input.arg1;\nreturn Math.floor(output);\n',\nNUMBER(widthDamperAssembyDwi)/NUMBER(widthSubassembly)\n)\n)", "IIF((SELECTEDVALUE(applyJackShafting)=='No' || SELECTEDVALUE(actuatorTorqueSize)!='Optimize'),0,EVALUATE('var output = input.arg1;return Math.floor(output);',NUMBER(widthDamperAssembyDwi)/NUMBER(widthSubassembly)))")],
		("IIF(((SELECTEDVALUE(applyJackShafting)=='No') || (SELECTEDVALUE(actuatorTorqueSize)!='Optimize')),0,\nEVALUATE(\n'var output = input.arg1;\nreturn Math.floor(output);\n',\nNUMBER(widthDamperAssembyDwi)/NUMBER(widthSubassembly)\n)\n)",
		 "IIF(((SELECTEDVALUE(applyJackShafting)=='No') || (SELECTEDVALUE(actuatorTorqueSize)!='Optimize')),0,EVALUATE('var output = input.arg1;return Math.floor(output);',NUMBER(widthDamperAssembyDwi)/NUMBER(widthSubassembly)))")),
	# same result as today
	('BtbImplementationConstraintAction', '4371', '871',
		[("IIF((SELECTEDVALUE(applyJackShafting)=='No' || SELECTEDVALUE(actuatorTorqueSize)!='Optimize'),0,\nEVALUATE(\n'var output = input.arg1;\nreturn Math.floor(output);\n',\nNUMBER(heightDamperAssemblyDhi)/NUMBER(heightSubassembly)\n)\n)", "IIF((SELECTEDVALUE(applyJackShafting)=='No' || SELECTEDVALUE(actuatorTorqueSize)!='Optimize'),0,EVALUATE('var output = input.arg1;return Math.floor(output);',NUMBER(heightDamperAssemblyDhi)/NUMBER(heightSubassembly)))")],
		("IIF(((SELECTEDVALUE(applyJackShafting)=='No') || (SELECTEDVALUE(actuatorTorqueSize)!='Optimize')),0,\nEVALUATE(\n'var output = input.arg1;\nreturn Math.floor(output);\n',\nNUMBER(heightDamperAssemblyDhi)/NUMBER(heightSubassembly)\n)\n)",
		 "IIF(((SELECTEDVALUE(applyJackShafting)=='No') || (SELECTEDVALUE(actuatorTorqueSize)!='Optimize')),0,EVALUATE('var output = input.arg1;return Math.floor(output);',NUMBER(heightDamperAssemblyDhi)/NUMBER(heightSubassembly)))")),
	# same result as today
	('BtbImplementationConstraintAction', '4651', '965',
		[("IIF(\n((COUNT(sectionframeThickness) > 0) && \nCFLOAT(SELECTEDVALUE(sectionframeThickness)) > CFLOAT(OBJECTATTRIBUTEF(cvsuniqueId,'frame_thickness')) ),\nCFLOAT(SELECTEDVALUE(sectionframeThickness)),CFLOAT(OBJECTATTRIBUTEF(cvsuniqueId,'frame_thickness')))", "IIF(((COUNT(sectionframeThickness) > 0) && CFLOAT(SELECTEDVALUE(sectionframeThickness)) > CFLOAT(OBJECTATTRIBUTEF(cvsuniqueId,'frame_thickness')) ),CFLOAT(SELECTEDVALUE(sectionframeThickness)),CFLOAT(OBJECTATTRIBUTEF(cvsuniqueId,'frame_thickness')))")],
		("IIF(\n((COUNT(sectionframeThickness) > 0) && \n(CFLOAT(SELECTEDVALUE(sectionframeThickness)) > CFLOAT(OBJECTATTRIBUTEF(cvsuniqueId,'frame_thickness'))) ),\nCFLOAT(SELECTEDVALUE(sectionframeThickness)),CFLOAT(OBJECTATTRIBUTEF(cvsuniqueId,'frame_thickness')))",
		 "IIF(((COUNT(sectionframeThickness) > 0) && (CFLOAT(SELECTEDVALUE(sectionframeThickness)) > CFLOAT(OBJECTATTRIBUTEF(cvsuniqueId,'frame_thickness'))) ),CFLOAT(SELECTEDVALUE(sectionframeThickness)),CFLOAT(OBJECTATTRIBUTEF(cvsuniqueId,'frame_thickness')))")),
	# same result as today (hinge NA keeps 2)
	('BtbImplementationConstraintAction', '5539', '1133',
		[("IIF((TEXT(attachment)=='Hingless'),0,IIF(CONTAINS(hingeType,'$[Continuous]'),NUMBER(doorHeightHi)/1000,IIF((CONTAINS(hingeType,'$[Standard]') && NUMBER(doorHeightHi)<=450),2,3)))", "IIF((TEXT(attachment)=='Hingless'),0,IIF(CONTAINS(hingeType,'$[FTV831]'),NUMBER(doorHeightHi)/1000,IIF((CONTAINS(hingeType,'$[FTV833]') && NUMBER(doorHeightHi)<=450),2,3)))")],
		("IIF((TEXT(attachment)=='Hingless'),0,IIF(CONTAINS(hingeType,'$[Continuous]'),NUMBER(doorHeightHi)/1000,IIF((NOT(CONTAINS(hingeType,'$[Standard]')) || (NUMBER(doorHeightHi) <= 450)),2,3)))",
		 "IIF((TEXT(attachment)=='Hingless'),0,IIF(CONTAINS(hingeType,'$[FTV831]'),NUMBER(doorHeightHi)/1000,IIF((NOT(CONTAINS(hingeType,'$[FTV833]')) || (NUMBER(doorHeightHi) <= 450)),2,3)))")),
]

TURN_ON = "1105"  # Round VCD frame depth rule: result 1 and its Show Error action active (Q5 follow-up)


def log(msg):
	print(f"[bracket_rule_formulas] {msg}")


def norm(text):
	return re.sub(r"\s+", "", text or "")


def execute():
	changed = 0
	for doctype, name, owner, olds, (new_c, new_f) in ITEMS:
		fields = ["constraint", "formula"] + (["bundle"] if doctype == C else ["implementation_constraint"])
		row = frappe.db.get_value(doctype, name, fields, as_dict=True)
		if not row:
			bundle = owner if doctype == C else frappe.db.get_value(C, owner, "bundle")
			if bundle and frappe.db.exists("BtbBundle", bundle):
				frappe.throw(f"bracket_rule_formulas: {doctype} {name} is missing on this site")
			log(f"{name}: not on this site, skipped")
			continue
		have = row.bundle if doctype == C else row.implementation_constraint
		if have != owner:
			frappe.throw(f"bracket_rule_formulas: {doctype} {name} belongs to {have}, expected {owner}")
		now = (norm(row.constraint), norm(row.formula))
		if now == (norm(new_c), norm(new_f)):
			log(f"{name}: already bracketed")
		elif now in {(norm(c), norm(f)) for c, f in olds}:
			frappe.db.set_value(doctype, name, {"constraint": new_c, "formula": new_f})
			changed += 1
			log(f"{name}: bracketed")
		else:
			frappe.throw(f"bracket_rule_formulas: {doctype} {name} has an unexpected text, left alone:\n"
				f"constraint: {row.constraint}\nformula: {row.formula}")
	turn_on()
	log(f"done, {changed} text(s) changed")


def turn_on():
	if not frappe.db.exists(C, TURN_ON):
		return
	if not frappe.db.get_value(C, TURN_ON, "result"):
		frappe.db.set_value(C, TURN_ON, "result", 1)
		log(f"{TURN_ON}: result set to 1 (runs under its always-on parent)")
	errors = frappe.get_all(A, filters={"implementation_constraint": TURN_ON, "type": "Show Error"},
		fields=["name", "active"])
	if len(errors) != 1:
		frappe.throw(f"bracket_rule_formulas: rule {TURN_ON} has {len(errors)} Show Error actions, expected 1")
	if not errors[0].active:
		frappe.db.set_value(A, errors[0].name, "active", 1)
		log(f"{TURN_ON}: error action {errors[0].name} activated")
