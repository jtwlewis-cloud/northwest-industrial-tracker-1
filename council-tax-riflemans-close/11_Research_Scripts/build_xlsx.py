import json
"""Build 02_Comparable_Evidence.xlsx (formula-driven) from the analysis outputs."""
import os, json, csv
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from common import *

res, sc, top5 = load()
S = res["subject"]
wb = Workbook()
NAVY = "1F3864"; GREY = "F2F2F2"
H = Font(bold=True, color="FFFFFF"); HF = PatternFill("solid", fgColor=NAVY)
INPUT = Font(color="0000CC"); ASSUME = PatternFill("solid", fgColor="FFF2CC"); CALC = Font(color="000000")
TITLE = Font(bold=True, size=14, color=NAVY); B = Font(bold=True)
thin = Side(style="thin", color="BFBFBF"); BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
BAND_FILL = {"C": "DDEBF7", "D": "BDD7EE", "E": "C6EFCE", "F": "FFEB9C", "G": "F8CBAD", "H": "E4DFEC"}

def header(ws, row, cols, widths=None):
    for i, c in enumerate(cols, 1):
        x = ws.cell(row=row, column=i, value=c); x.font = H; x.fill = HF; x.alignment = Alignment(wrap_text=True, vertical="top"); x.border = BOX
    if widths:
        for i, w in enumerate(widths, 1): ws.column_dimensions[get_column_letter(i)].width = w
    ws.row_dimensions[row].height = 32

def title(ws, t, sub=None):
    ws["A1"] = t; ws["A1"].font = TITLE
    if sub: ws["A2"] = sub; ws["A2"].font = Font(italic=True, color="595959")
    ws["A3"] = "Key: blue text = verified input from a cited source; yellow fill = assumption; black = formula / derived. Retrieved " + ACCESSED + "."
    ws["A3"].font = Font(size=8, color="595959")

def band_cf(ws, rng):
    for b, col in BAND_FILL.items():
        ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=[f'"{b}"'], fill=PatternFill("solid", fgColor=col)))

# ================================================================ 8. Retrospective Valuation (built first: holds named assumptions)
rv = wb.active; rv.title = "Retrospective Valuation"
title(rv, "Indicative retrospective valuation at 1 April 1991 - 6 Riflemans Close",
      "Secondary cross-checks only. The VOA states it does not use house price indices; these figures are not evidence of a 1991 sale.")
rows = [
 ("Subject sale price (HMLR PPD, new build, 26 Jun 2020)", S["sale_price"], "input", "HMLR PPD SK9 6DU"),
 ("Subject EPC total floor area (m2)", S["epc_area_m2"], "input", "EPC 2068-7098-7307-6390-8234"),
 ("UK HPI Cheshire East detached - Jan 1995", res["indices"]["ce_detached_1995_01"], "input", "UK HPI"),
 ("UK HPI Cheshire East detached - Jun 2020", res["indices"]["ce_detached_2020_06"], "input", "UK HPI"),
 ("UK HPI England - Apr 1991", res["indices"]["england_1991_04"], "input", "UK HPI (quarterly back-series)"),
 ("UK HPI England - Jan 1995", res["indices"]["england_1995_01"], "input", "UK HPI"),
 ("UK HPI United Kingdom - Apr 1991", res["indices"]["uk_1991_04"], "input", "UK HPI"),
 ("UK HPI United Kingdom - Jan 1995", res["indices"]["uk_1995_01"], "input", "UK HPI"),
 ("North West Apr-91 to Jan-95 bridge (ASSUMPTION)", 0.93, "assume", "Unverified: NW prices broadly flat/rising 1990-95 (UKHR T47a snippet); no regional UK HPI before 1995"),
 ("New-build premium removed (ASSUMPTION, base case)", 0.0, "assume", "Reg 6 values the dwelling in its state at the relevant date (new); deduction tested in sensitivity only"),
 ("Band E ceiling (s.5 LGFA 1992)", 120000, "input", "LGFA 1992 s.5(2)"),
 ("Band F ceiling (s.5 LGFA 1992)", 160000, "input", "LGFA 1992 s.5(2)"),
 (None, None, None, None),
 ("Approach 1 - direct indexation of the subject's own 2020 sale", None, None, None),
 ("Local factor Jun-20 to Jan-95 (CE detached)", "=B7/B8", "calc", "Indicative 1991 value = price x (1991 index / sale-date index)"),
 ("Bridge Jan-95 to Apr-91 - England", "=B9/B10", "calc", ""),
 ("Bridge Jan-95 to Apr-91 - UK", "=B11/B12", "calc", ""),
 ("Indicative 1991 value - England bridge", "=B5*(1-B14)*B19*B20", "calc", ""),
 ("Indicative 1991 value - UK bridge", "=B5*(1-B14)*B19*B21", "calc", ""),
 ("Indicative 1991 value - NW sensitivity bridge", "=B5*(1-B14)*B19*B13", "calc", ""),
 ("2020 price at which subject reaches Band E (UK bridge)", "=B15/(B19*B21)", "calc", ""),
 (None, None, None, None),
 ("Approach 2 - VOA relativity implied by the Elan scheme's own bandings", None, None, None),
 ("Highest Band F new-build sale, indexed to Jun 2020 (No. 8)", res["scheme_relativity"]["highest_F_adj"], "input", "No. 8: £599,995 Aug 2020, 148 m2, Band F"),
 ("Lowest Band G new-build sale, indexed to Jun 2020 (No. 2)", res["scheme_relativity"]["lowest_G_adj"], "input", "No. 2: £605,000 Sep 2020, 165 m2, Band G"),
 ("Implied F/G boundary (mid-point), Jun 2020 prices", "=AVERAGE(B28:B29)", "calc", "Overlap shows size, not price alone, drove the F/G split"),
 ("Implied ratio 1991 value / 2020 price", "=B16/B30", "calc", ""),
 ("Implied E/F boundary in Jun 2020 new-build prices", "=B15/B31", "calc", ""),
 ("Subject implied 1991 value", "=B5*B31", "calc", ""),
 ("Subject price above implied E/F boundary", "=B5/B32-1", "calc", ""),
 (None, None, None, None),
 ("Approach 3 - 1991 rate bracket from banded floor areas (houses, same scheme)", None, None, None),
 ("Largest Band F house - EPC m2 (No. 8)", res["rate_bracket"]["largest_F_house"][1], "input", "EPC"),
 ("Smallest Band G house - EPC m2 (No. 4)", res["rate_bracket"]["smallest_G_house"][1], "input", "EPC"),
 ("Max 1991 rate implied by F (£/m2)", "=B16/B37", "calc", "Band F ceiling / largest F area"),
 ("Min 1991 rate implied by G (£/m2)", "=B16/B38", "calc", "Band F ceiling / smallest G area"),
 ("Subject at min rate", "=B6*B40", "calc", "Lower bound under strict proportionality"),
 ("Subject at max rate", "=B6*B39", "calc", "Smaller houses usually carry higher £/m2: true value likely near/above this"),
 (None, None, None, None),
 ("Reconciliation (professional judgement)", None, None, None),
 ("Low scenario", "=MIN(B24,B41)", "calc", "Requires unverified NW bridge or strict proportionality"),
 ("Base scenario", "=AVERAGE(B23,B33)", "calc", "Average of UK-bridge indexation and scheme relativity"),
 ("High scenario", "=MAX(B22,B42)", "calc", "England bridge"),
 ("Base scenario band", '=IF(B46<=B15,"E",IF(B46<=B16,"F","G"))', "calc", ""),
 ("Base scenario headroom above Band E ceiling", "=B46-B15", "calc", ""),
]
header(rv, 4, ["Inputs and calculations", "Value", "Type", "Source / note"], [62, 16, 9, 90])
r0 = 5
for i, (a, b, t, n) in enumerate(rows):
    r = r0 + i
    if a is None: continue
    rv.cell(row=r, column=1, value=a)
    if b is None and t is None:
        rv.cell(row=r, column=1).font = B; rv.cell(row=r, column=1).fill = PatternFill("solid", fgColor=GREY); continue
    c = rv.cell(row=r, column=2, value=b); rv.cell(row=r, column=3, value=t); rv.cell(row=r, column=4, value=n)
    if t == "input": c.font = INPUT
    if t == "assume": c.fill = ASSUME
for r in range(r0, r0 + len(rows)):
    a = rv.cell(row=r, column=1).value or ""
    v = rv.cell(row=r, column=2)
    if any(k in a for k in ("price", "value", "Indicative", "boundary", "Highest", "Lowest", "ceiling", "Subject at", "scenario", "headroom")) and "ratio" not in a and "above implied" not in a and "band" not in a.split()[-1]:
        v.number_format = '£#,##0'
    if "factor" in a.lower() or "Bridge" in a or "ratio" in a or "bridge (" in a: v.number_format = "0.0000"
    if "premium removed" in a or "above implied" in a: v.number_format = "0.0%"
    if "rate" in a and "£/m2" in a: v.number_format = '£#,##0'
assert rv["A5"].value.startswith("Subject sale price") and rv["A15"].value.startswith("Band E") and rv["A19"].value.startswith("Local factor")
assert rv["A28"].value.startswith("Highest Band F") and rv["A37"].value.startswith("Largest Band F") and rv["A46"].value == "Base scenario"

# ================================================================ 1. Executive Summary
es = wb.create_sheet("Executive Summary", 0)
title(es, "6 Riflemans Close, Wilmslow SK9 6DU - Council Tax band investigation (Band F, proposed Band E)",
      "Research workbook. Not a RICS Red Book valuation; not prepared or signed by a qualified surveyor.")
es.column_dimensions["A"].width = 58; es.column_dimensions["B"].width = 22; es.column_dimensions["C"].width = 80
lines = [
 ("Overall assessment", "WEAK", "Evidence does not support a value at 1 April 1991 of £120,000 or less."),
 ("Recommendation", "Do not submit now", "Obtain further evidence (see Evidence Gaps). Re-assess if Nos 12/14 sell at or above the subject's value."),
 ("Current band / effective date", "F / 11 Jan 2020", "VOA ref 20115916500609; improvement indicator: No"),
 ("Built / developer", "2019-20 / Elan Homes", "Developer per agents' particulars for neighbouring houses"),
 ("EPC floor area", "120 m2 (1,292 sq ft)", "EPC is not a verified GIA"),
 ("Own sale (HMLR)", "£505,495 (26 Jun 2020, new)", ""),
 ("Base-case indicative 1991 value", "='Retrospective Valuation'!B46", "Average of indexation (UK bridge) and scheme relativity"),
 ("Low / high scenario", "='Retrospective Valuation'!B45", "='Retrospective Valuation'!B47"),
 ("Headroom above Band E ceiling (base)", "='Retrospective Valuation'!B49", ""),
 ("Same house size on same street", "No. 9: 121 m2, £514,995 new (Dec 2019), Band F", "Direct adverse evidence"),
 ("Lower-band evidence on same street", "Nos 12 & 14: 131 m2 detached bungalows, Band E (2026)", "Different type (bungalow), different build/developer, recently entered"),
 ("Annual saving if Band E (2026/27, Wilmslow)", "='Sensitivity Analysis'!D25", "Band F £3,507.88 vs Band E £2,968.20"),
 ("Challenge route", "Band review (no appeal right)", "Proposal windows (6 months) appear to have expired unless a new taxpayer within 6 months"),
]
header(es, 5, ["Item", "Finding", "Comment"])
for i, (a, b, c) in enumerate(lines, start=6):
    es.cell(row=i, column=1, value=a).font = B; es.cell(row=i, column=2, value=b); es.cell(row=i, column=3, value=c)
    for col in (2, 3):
        if isinstance(es.cell(row=i, column=col).value, str) and es.cell(row=i, column=col).value.startswith("="):
            es.cell(row=i, column=col).number_format = '£#,##0'
es["B6"].font = Font(bold=True, color="C00000", size=12)
es.cell(row=21, column=1, value="Sheet guide").font = B
for i, s in enumerate(["Subject Property", "Immediate Development Bandings", "Wider Council Tax Comparables", "Historical Trans 1989-1993",
                        "Land Registry Transactions", "EPC and Floor Area Analysis", "Retrospective Valuation", "Sensitivity Analysis",
                        "Five Strongest Comparables", "Sources and Research Log", "Evidence Gaps", "Index Data"], start=22):
    es.cell(row=i, column=1, value=s)

# ================================================================ 2. Subject Property
sp = wb.create_sheet("Subject Property", 1)
title(sp, "Subject property - verified facts, assumptions and unavailable items")
header(sp, 5, ["Attribute", "Value", "Status", "Source"], [40, 60, 16, 80])
items = [
 ("Address", "6 Riflemans Close, Wilmslow, Cheshire SK9 6DU", "Verified", "VOA; HMLR PPD; EPC"),
 ("Billing authority / parish", "Cheshire East Council / Wilmslow Town Council", "Verified", "VOA; postcodes.io; Cheshire East charges"),
 ("Ward", "Wilmslow West and Chorley", "Verified", "postcodes.io"),
 ("Council Tax band", "F", "Verified", "VOA property page"),
 ("Band effective from", "11 January 2020", "Verified", "VOA property page"),
 ("Improvement indicator / court code", "No / None", "Verified", "VOA property page"),
 ("Local authority reference", "20115916500609", "Verified", "VOA property page"),
 ("Property type", "Detached house", "Verified", "EPC; HMLR PPD (D)"),
 ("Tenure", "Freehold", "Verified", "HMLR PPD (F)"),
 ("Construction / completion", "Completed c. late 2019 - early 2020 (band from 11 Jan 2020; EPC 26 Mar 2020; sold new 26 Jun 2020)", "Verified (inferred dates)", "VOA; EPC; HMLR"),
 ("Developer", "Elan Homes", "Reasonable assumption", "Agents state Elan Homes built the Riflemans Close houses in 2020 (e.g. No. 8 listing); not stated for No. 6"),
 ("Development name / consent", "Lindow Field(s), plot 9 (reservation agreement); consent unconfirmed (Elan 'Lindow Fields' or 'The Larches', Moor Lane; possibly 16/1560M)", "Unverified", "Elan news releases; Cheshire East committee papers (web search)"),
 ("House type / model name", "Elan 'Southwold' (integral single garage)", "Owner document", "Reservation agreement 8 Dec 2019"),
 ("Incentives", "Headline £514,995 reduced to £505,495; incentives from seller £25,274 (SDLT £15,274 + deposit £10,000); Help to Buy loan £101,099. Net effective £480,221", "Verified (completion statement)", "Completion statement; incentives form 16 Dec 2019"),
 ("Local growth adjustment", "HMLR repeat sales 1995-2000 to 2017-23: local detached growth / CE index = 1.149 median (n=92); 1.107 where VOA improvement indicator No (n=15)", "Calculated", "repeat_sales.py; 08_Supporting_Evidence/analysis"),
 ("EPC total floor area", "120 m2 (1,292 sq ft)", "Verified (EPC measure)", "EPC 2068-7098-7307-6390-8234, 26 Mar 2020"),
 ("Gross internal area (RICS)", "Unavailable - EPC area used as proxy for all properties", "Unavailable", ""),
 ("EPC rating", "B (84), potential A (93)", "Verified", "EPC"),
 ("Bedrooms / bathrooms", "4 bedrooms; en-suite, bathroom, ground-floor cloakroom", "Verified (brochure)", "Elan Lindow Fields brochure p.17"),
 ("Storeys", "Two (assumed)", "Assumption", "Detached house of 120 m2; not verified"),
 ("Garage / parking", "Integral single garage 5.25 x 2.40 m (12.6 m2 / 136 sq ft); driveway", "Verified (brochure)", "Elan Lindow Fields brochure p.17"),
 ("Brochure total area", "1,283 sq ft (119.2 m2) incl. garage; living space c.1,147 sq ft (106.6 m2). EPC 120 m2 matches gross figure", "Verified (brochure); deduction calculated", "Brochure p.17"),
 ("No. 9 house type", "Brandon Special: 1,298 sq ft (120.6 m2) living space + detached single garage; owner reports later c.150 sq ft extension (VOA improvement indicator Yes)", "Brochure p.16; owner information", "Brochure; VOA"),
 ("Plot size", "Unavailable", "Unavailable", "Title plan / INSPIRE polygon not obtained"),
 ("Original purchase price and date", "£505,495, 26 June 2020 (new build, standard price paid)", "Verified", "HMLR PPD"),
 ("Subsequent sales", "None recorded to Dec 2026", "Verified", "HMLR PPD"),
 ("Planning history / extensions", "Unavailable (Cheshire East portal under maintenance); VOA improvement indicator 'No'", "Partly verified", ""),
 ("Comparable same-size house on street", "No. 9: 121 m2, sold new £514,995 (16 Dec 2019), Band F (indicator Yes)", "Verified", "VOA; EPC; HMLR"),
]
for i, row in enumerate(items, start=6):
    for j, v in enumerate(row, 1):
        c = sp.cell(row=i, column=j, value=v); c.alignment = Alignment(wrap_text=True, vertical="top")
    st = row[2]
    sp.cell(row=i, column=3).fill = PatternFill("solid", fgColor="C6EFCE" if st.startswith("Verified") else ("FFF2CC" if "ssumption" in st else "F8CBAD"))

# ================================================================ Index Data (lookup for formulas)
ix = wb.create_sheet("Index Data")
title(ix, "UK HPI - Cheshire East (detached and all property types), monthly", "Source: HM Land Registry UK House Price Index, retrieved " + ACCESSED)
header(ix, 5, ["Period (YYYY-MM)", "CE detached index", "CE all types index"], [18, 18, 18])
hpi = pd.read_csv(os.path.join(EV, "house_price_indices", "UKHPI_Cheshire_East_by_property_type_1995-2026.csv"))
for i, (_, r) in enumerate(hpi.iterrows(), start=6):
    ix.cell(row=i, column=1, value=str(r["Period"])); ix.cell(row=i, column=2, value=r["House price index Detached houses"]).font = INPUT
    ix.cell(row=i, column=3, value=r["House price index All property types"]).font = INPUT
IXLAST = 5 + len(hpi)
def idx_formula(cell_date):  # date text cell YYYY-MM-DD -> detached index (falls back to latest month)
    return f'IFERROR(INDEX(\'Index Data\'!$B$6:$B${IXLAST},MATCH(LEFT({cell_date},7),\'Index Data\'!$A$6:$A${IXLAST},0)),\'Index Data\'!$B${IXLAST})'

# ================================================================ 3. Immediate Development Bandings
idb = wb.create_sheet("Immediate Development Bandings", 2)
title(idb, "Riflemans Close (SK9 6DU) - every dwelling: band, EPC, price paid", "Indexed 1991 value uses UK bridge (Retrospective Valuation!B21) - cross-check only")
cols = ["No.", "Address", "Band", "Band effective", "Improvement ind.", "EPC type", "EPC m2", "EPC sq ft", "% diff vs subject", "First sale date", "First sale price",
        "New build?", "PPD category", "£/sq ft (first sale)", "CE detached index at sale", "Price indexed to Jun 2020", "Indicative 1991 value (UK bridge)", "Indicative band", "Subsequent sales", "Comment"]
header(idb, 5, cols, [5, 34, 6, 15, 10, 17, 8, 9, 10, 12, 13, 8, 9, 10, 10, 13, 14, 9, 40, 60])
comments = {"6": "SUBJECT", "9": "Same size as subject (121 m2), same developer and date - Band F (adverse)", "8": "Larger (148 m2) - Band F; 2026 asking 'offers over £775,000'",
            "12": "Detached bungalow, entered list 2026 - Band E. PPD records are category B / type 'O' (not standard market sales)",
            "14": "Detached bungalow, entered list 2026 - Band E. 2021 PPD record £167,000 category B / 'O' (likely land/plot)",
            "1": "Affordable / shared-ownership semi (category B sale)", "3": "Affordable / shared-ownership semi", "5": "Affordable / shared-ownership semi", "7": "Affordable / shared-ownership semi",
            "2": "Improvement indicator Yes (altered since banding; band may be reviewed on next sale)", "4": "", "10": "", "11": ""}
st = sorted(res["street"], key=lambda s: int(s["no"]))
for i, s in enumerate(st, start=6):
    vals = [int(s["no"]), s["address"], s["band"], s["band_effective"], s["improvement_indicator"], s["epc_type"], s["epc_area_m2"], f"=G{i}*10.7639",
            f"=G{i}/'Retrospective Valuation'!$B$6-1", s.get("first_date", ""), s.get("first_price", ""), s.get("first_new", ""), s.get("first_cat", ""),
            f'=IF(K{i}="","",K{i}/H{i})', f'=IF(J{i}="","",{idx_formula(f"J{i}")})', f'=IF(K{i}="","",K{i}*\'Retrospective Valuation\'!$B$8/O{i})',
            f'=IF(K{i}="","",IF(M{i}<>"A","n/a - non-market (cat. B)",K{i}*\'Retrospective Valuation\'!$B$7/O{i}*\'Retrospective Valuation\'!$B$21))',
            f'=IF(OR(Q{i}="",NOT(ISNUMBER(Q{i}))),"",IF(Q{i}<=\'Retrospective Valuation\'!$B$15,"E",IF(Q{i}<=\'Retrospective Valuation\'!$B$16,"F","G")))',
            "; ".join(f'{x["date"]} £{x["price"]:,} ({x["cat"]})' for x in s["sales"][1:]), comments.get(s["no"], "")]
    for j, v in enumerate(vals, 1):
        c = idb.cell(row=i, column=j, value=v)
        if j in (3, 4, 5, 6, 7, 10, 11, 12, 13): c.font = INPUT
    for j, f in ((8, "#,##0"), (9, "0%"), (11, "£#,##0"), (14, "£#,##0"), (15, "0.0"), (16, "£#,##0"), (17, "£#,##0")):
        idb.cell(row=i, column=j).number_format = f
    if s["no"] == "6":
        for j in range(1, len(cols) + 1): idb.cell(row=i, column=j).font = Font(bold=True, color="0000CC")
band_cf(idb, f"C6:C{5+len(st)}"); band_cf(idb, f"R6:R{5+len(st)}")
idb.auto_filter.ref = f"A5:{get_column_letter(len(cols))}{5+len(st)}"; idb.freeze_panes = "C6"

# ================================================================ 4. Wider Council Tax Comparables (full schedule)
wc = wb.create_sheet("Wider Council Tax Comparables", 3)
title(wc, "Detached dwellings within c.1.7 km with EPC floor area - full comparable schedule",
      "Score is band-blind (band is never an input). EPC areas of older houses may include post-1993 extensions not reflected in their band.")
ccols = ["Ref", "Address", "Postcode", "Distance (m)", "Distance (miles)", "Band", "Property type (EPC)", "Construction (era)", "Developer", "House type", "Bedrooms",
         "Floor area m2 (EPC)", "Floor area sq ft", "% diff vs subject", "Plot size", "Garage / parking", "Transaction date (latest)", "Transaction price (latest)",
         "Transaction classification", "£/sq ft", "Price indexed to Jun 2020", "Indicative 1991 value (UK bridge)", "Band effective", "Improvement ind.",
         "Score: type", "Score: size", "Score: age", "Score: proximity", "Score: evidence", "Score: developer", "Total score (band-blind)", "Comparable quality",
         "VOA URL", "EPC URL", "Verification status", "All price-paid records / commentary"]
header(wc, 5, ccols, [7, 36, 9, 9, 8, 6, 16, 26, 10, 9, 8, 9, 9, 9, 8, 9, 12, 12, 16, 9, 12, 12, 13, 9, 6, 6, 6, 6, 6, 6, 9, 11, 30, 30, 22, 60])
scs = sc.sort_values(["score", "dist_m"], ascending=[False, True]).reset_index(drop=True)
for k, r in scs.iterrows():
    i = 6 + k
    lp = r["last_sale_price"] if not pd.isna(r["last_sale_price"]) else ""
    ld = r["last_sale_date"] if isinstance(r["last_sale_date"], str) else ""
    cat = r["last_sale_category"] if isinstance(r.get("last_sale_category"), str) else ""
    dev = "Elan Homes (agent statements)" if "Riflemans Close" in r["address"] and r["epc_type"] == "Detached house" else ("Unknown (not Elan scheme)" if "Riflemans Close" in r["address"] else "Unknown")
    vals = [f"C{k+1:03d}", r["address"], r["postcode"], int(r["dist_m"]), f"=D{i}/1609.34", r["band"], r["epc_type"], r["era"], dev, "Unavailable", "Unavailable",
            r["epc_area_m2"], f"=L{i}*10.7639", f"=L{i}/'Retrospective Valuation'!$B$6-1", "Unavailable", "Unavailable", ld, lp,
            ("HMLR PPD verified completed sale (cat. " + cat + ")") if lp != "" else "No PPD sale since 1995",
            f'=IF(R{i}="","",R{i}/M{i})', f'=IF(R{i}="","",R{i}*\'Retrospective Valuation\'!$B$8/{idx_formula(f"Q{i}")})',
            f'=IF(R{i}="","",R{i}*\'Retrospective Valuation\'!$B$7/{idx_formula(f"Q{i}")}*\'Retrospective Valuation\'!$B$21)',
            r.get("band_effective", "") if isinstance(r.get("band_effective", ""), str) else "", r.get("improvement_indicator", "") if isinstance(r.get("improvement_indicator", ""), str) else "",
            r["s_type"], r["s_size"], r["s_age"], r["s_prox"], r["s_evid"], r["s_dev"], f"=MIN(100,SUM(Y{i}:AD{i}))",
            f'=IF(AE{i}>=75,"Strong",IF(AE{i}>=60,"Moderate",IF(AE{i}>=45,"Weak","Poor")))',
            r["voa_url"], r["epc_url"], "Band, EPC area and PPD verified from official registers; other attributes unavailable", r["all_sales"] if isinstance(r["all_sales"], str) else ""]
    for j, v in enumerate(vals, 1):
        c = wc.cell(row=i, column=j, value=v)
        if j in (2, 3, 4, 6, 7, 12, 17, 18, 23, 24): c.font = INPUT
    for j, f in ((5, "0.00"), (13, "#,##0"), (14, "0%"), (18, "£#,##0"), (20, "£#,##0"), (21, "£#,##0"), (22, "£#,##0")):
        wc.cell(row=i, column=j).number_format = f
WCLAST = 5 + len(scs)
band_cf(wc, f"F6:F{WCLAST}")
wc.conditional_formatting.add(f"AF6:AF{WCLAST}", CellIsRule(operator="equal", formula=['"Strong"'], fill=PatternFill("solid", fgColor="C6EFCE")))
wc.conditional_formatting.add(f"AF6:AF{WCLAST}", CellIsRule(operator="equal", formula=['"Moderate"'], fill=PatternFill("solid", fgColor="FFEB9C")))
wc.auto_filter.ref = f"A5:{get_column_letter(len(ccols))}{WCLAST}"; wc.freeze_panes = "C6"
r = WCLAST + 2
wc.cell(row=r, column=1, value="Scoring methodology (band-blind)").font = B
for t in ["Type (max 25): detached house 25; detached bungalow 15; other detached 10.",
          "Size (max 25): 25 x (1 - |floor-area difference| / 25%), floor 0. EPC total floor area used consistently for all properties.",
          "Age (max 20): built 2015 or later 20; 1994-2014 12; pre-1994/unknown 6. Build date from HMLR new-build sale or VOA list-entry date (indicator 'No').",
          "Proximity (max 15): same street 15; <=400 m 12; <=800 m 8; <=1,200 m 5; further 2 (postcode centroid distance).",
          "Evidence (max 10): HMLR sale on record 10; band + EPC only 6.  Developer (max 5): same Elan scheme 5.",
          "Quality: Strong >=75; Moderate 60-74; Weak 45-59; Poor <45. Council Tax band is NOT an input, so scores do not favour any outcome."]:
    r += 1; wc.cell(row=r, column=1, value=t)

# ================================================================ 5. Historical Transactions 1989-1993
ht = wb.create_sheet("Historical Trans 1989-1993", 4)
title(ht, "Completed transactions 1 April 1989 - 31 March 1993", "No verified transactions were obtained. Searches recorded below.")
header(ht, 5, ["Ref", "Address", "Source", "Publication date", "Reported price", "Transaction date", "Classification", "Characteristics", "Outcome / note"], [6, 30, 40, 14, 12, 14, 18, 30, 70])
hrows = [
 ("H01", "-", "Web search: Wilmslow 1990-92 detached prices / Moor Lane / South Wilmslow", "-", "-", "-", "None found", "-", "Only current listings returned"),
 ("H02", "-", "British Newspaper Archive (Wilmslow Express, MEN property pages)", "-", "-", "-", "Not accessible", "-", "Subscription service; host not reachable from research environment - manual search required"),
 ("H03", "-", "Cheshire Archives & Local Studies / Wilmslow Library", "-", "-", "-", "Not accessible online", "-", "Requires in-person or email request"),
 ("H04", "-", "HMLR Price Paid Data", "-", "-", "-", "Out of range", "-", "Public PPD begins 1 January 1995"),
 ("H05", "-", "Valuation Tribunal decisions (Wilmslow)", "-", "-", "-", "None found", "-", "Site search returned no Wilmslow banding decisions"),
 ("H06", "6 Riflemans Close", "Subject", "-", "-", "-", "Not applicable", "Built 2019-20", "No 1989-93 sale possible: dwelling did not exist; VOA values by reference to the established tone of comparable banded dwellings"),
]
for i, row in enumerate(hrows, start=6):
    for j, v in enumerate(row, 1): ht.cell(row=i, column=j, value=v).alignment = Alignment(wrap_text=True, vertical="top")

# ================================================================ 6. Land Registry Transactions
lr = wb.create_sheet("Land Registry Transactions", 5)
title(lr, "HMLR Price Paid Data - Riflemans Close and detached comparables (sales 2018-2026)",
      "Post-1995 transactions are NOT qualifying 1989-93 evidence; used for relative market positioning only.")
lcols = ["Address", "Band", "EPC m2", "Sale date", "Price", "Type", "New build", "Category", "CE detached index", "Price indexed to Jun 2020", "Indexed £/sq ft", "Relative to subject (Jun-20 £505,495)", "Improvement ind.", "Source"]
header(lr, 5, lcols, [36, 6, 8, 12, 12, 6, 8, 8, 10, 14, 10, 14, 10, 30])
i = 6
pp = pd.read_csv(os.path.join(EV, "land_registry", "HMLR_PPD_SK9_6DU_2026-12-12.csv"))
bands = {s["no"]: (s["band"], s["epc_area_m2"], s["improvement_indicator"]) for s in st}
for _, p in pp.sort_values(["deed_date"]).iterrows():
    b, a, ii = bands.get(str(p["paon"]), ("", None, ""))
    vals = [f'{p["paon"]} Riflemans Close, Wilmslow, SK9 6DU', b, a, p["deed_date"], int(p["price_paid"]), p["property_type"], p["new_build"], p["transaction_category"]]
    for j, v in enumerate(vals, 1): lr.cell(row=i, column=j, value=v).font = INPUT
    lr.cell(row=i, column=9, value=f"={idx_formula(f'D{i}')}"); lr.cell(row=i, column=10, value=f"=E{i}*'Retrospective Valuation'!$B$8/I{i}")
    lr.cell(row=i, column=11, value=f'=IF(C{i}="","",J{i}/(C{i}*10.7639))'); lr.cell(row=i, column=12, value=f"=J{i}/'Retrospective Valuation'!$B$5-1")
    lr.cell(row=i, column=13, value=ii); lr.cell(row=i, column=14, value="HMLR PPD (SK9 6DU)")
    i += 1
for _, r in scs[(scs["last_sale_date"].fillna("") >= "2018-01") & (~scs["address"].str.contains("Riflemans Close"))].sort_values("last_sale_date").iterrows():
    vals = [r["address"], r["band"], r["epc_area_m2"], r["last_sale_date"], float(r["last_sale_price"]), "", "", r.get("last_sale_category", "")]
    for j, v in enumerate(vals, 1): lr.cell(row=i, column=j, value=v).font = INPUT
    lr.cell(row=i, column=9, value=f"={idx_formula(f'D{i}')}"); lr.cell(row=i, column=10, value=f"=E{i}*'Retrospective Valuation'!$B$8/I{i}")
    lr.cell(row=i, column=11, value=f'=IF(C{i}="","",J{i}/(C{i}*10.7639))'); lr.cell(row=i, column=12, value=f"=J{i}/'Retrospective Valuation'!$B$5-1")
    lr.cell(row=i, column=13, value=r.get("improvement_indicator", "") if isinstance(r.get("improvement_indicator", ""), str) else "")
    lr.cell(row=i, column=14, value="HMLR PPD (area survey)")
    i += 1
for rr in range(6, i):
    for j, f in ((5, "£#,##0"), (9, "0.0"), (10, "£#,##0"), (11, "£#,##0"), (12, "0%")): lr.cell(row=rr, column=j).number_format = f
band_cf(lr, f"B6:B{i-1}"); lr.auto_filter.ref = f"A5:N{i-1}"; lr.freeze_panes = "B6"
LRLAST = i - 1

# ================================================================ 7. EPC and Floor Area Analysis
ep = wb.create_sheet("EPC and Floor Area Analysis", 6)
title(ep, "Band distribution of detached dwellings by EPC floor area (formula-driven from 'Wider Council Tax Comparables')",
      "EPC total floor area is a consistent but unverified measure. Older houses' EPC areas can include post-1993 extensions.")
header(ep, 5, ["Floor area band (m2)", "From", "To", "Band D", "Band E", "Band F", "Band G", "Total", "% in E or lower", "Of which built 2015+ : E", "Built 2015+ : F", "Built 2015+ : G"], [20, 8, 8, 9, 9, 9, 9, 9, 12, 14, 12, 12])
W = "'Wider Council Tax Comparables'"
for k, (lo, hi) in enumerate([(70, 89.9), (90, 99.9), (100, 109.9), (110, 119.9), (120, 129.9), (130, 139.9), (140, 149.9), (150, 169.9), (170, 199.9), (200, 999)]):
    i = 6 + k
    ep.cell(row=i, column=1, value=f"{lo}-{int(hi+0.1) if hi < 999 else '+'}"); ep.cell(row=i, column=2, value=lo); ep.cell(row=i, column=3, value=hi)
    for j, b in zip(range(4, 8), "DEFG"):
        ep.cell(row=i, column=j, value=f'=COUNTIFS({W}!$F$6:$F${WCLAST},"{b}",{W}!$L$6:$L${WCLAST},">="&$B{i},{W}!$L$6:$L${WCLAST},"<="&$C{i})')
    ep.cell(row=i, column=8, value=f"=SUM(D{i}:G{i})"); ep.cell(row=i, column=9, value=f'=IF(H{i}=0,"",(D{i}+E{i})/H{i})').number_format = "0%"
    for j, b in zip(range(10, 13), "EFG"):
        ep.cell(row=i, column=j, value=f'=COUNTIFS({W}!$F$6:$F${WCLAST},"{b}",{W}!$L$6:$L${WCLAST},">="&$B{i},{W}!$L$6:$L${WCLAST},"<="&$C{i},{W}!$AA$6:$AA${WCLAST},20)')
ep["A18"] = "Subject: 120 m2 detached house, built 2019-20, Band F. Same-street same-size house (No. 9, 121 m2) also Band F."
ep["A19"] = "Reading: older (pre-1994) detached houses of 100-139 m2 are predominantly Band E; recent new-build detached houses of similar size are banded F."
ep["A20"] = "This pattern is consistent with a 1991-value premium for new, high-specification housing - but is also the core of any 'inconsistency' argument."

# ================================================================ 9. Sensitivity Analysis
sa = wb.create_sheet("Sensitivity Analysis", 8)
title(sa, "Sensitivity - indicative 1991 value (bridge x new-build premium) and Council Tax financial scenarios")
sa["A5"] = "Indicative 1991 value of subject"; sa["A5"].font = B
sa["A6"] = "New-build premium removed ->";
nbps = [0, 0.05, 0.10, 0.15]
for j, n in enumerate(nbps, start=2): c = sa.cell(row=6, column=j, value=n); c.number_format = "0%"; c.fill = ASSUME
brs = [("NW sensitivity (assumed)", "='Retrospective Valuation'!B13"), ("UK bridge", "='Retrospective Valuation'!B21"), ("England bridge", "='Retrospective Valuation'!B20")]
for k, (nm, f) in enumerate(brs, start=7):
    sa.cell(row=k, column=1, value=nm); sa.cell(row=k, column=6, value=f).number_format = "0.0000"
    for j in range(2, 6):
        col = get_column_letter(j)
        sa.cell(row=k, column=j, value=f"='Retrospective Valuation'!$B$5*(1-{col}$6)*'Retrospective Valuation'!$B$19*$F{k}").number_format = '£#,##0'
sa["F6"] = "Bridge factor"
sa.conditional_formatting.add("B7:E9", CellIsRule(operator="lessThanOrEqual", formula=["'Retrospective Valuation'!$B$15"], fill=PatternFill("solid", fgColor="C6EFCE")))
sa.conditional_formatting.add("B7:E9", CellIsRule(operator="greaterThan", formula=["'Retrospective Valuation'!$B$15"], fill=PatternFill("solid", fgColor="FFEB9C")))
sa["A10"] = "Green = Band E (<=£120,000); amber = Band F. Only cells combining the unverified NW bridge with a >=10% new-build deduction fall in Band E."
sa["A12"] = "Council Tax - Wilmslow Town Council area totals (Cheshire East + police + fire + town council)"; sa["A12"].font = B
header(sa, 13, ["Year", "Band D", "Band E", "Band F", "Annual saving F->E", "Status", "Days liable (scenario A: owner from 26 Jun 2020)", "Days in year", "Saving scenario A", "Saving scenario B (from 11 Jan 2020)"], [30, 12, 12, 12, 14, 30, 14, 10, 14, 16])
est = ct_band_d_estimates()
years = ["2019/20", "2020/21", "2021/22", "2022/23", "2023/24", "2024/25", "2025/26", "2026/27"]
days_A = {"2019/20": 0, "2020/21": 279}; days_B = {"2019/20": 81}
diy = {"2019/20": 366, "2020/21": 365, "2021/22": 365, "2022/23": 365, "2023/24": 366, "2024/25": 365, "2025/26": 365, "2026/27": 365}
for k, y in enumerate(years, start=14):
    sa.cell(row=k, column=1, value=y)
    if y in CT_VERIFIED:
        v = CT_VERIFIED[y]
        for j, key in ((2, "D"), (3, "E"), (4, "F")): sa.cell(row=k, column=j, value=v[key]).font = INPUT
        sa.cell(row=k, column=6, value="Verified - " + v["src"])
    else:
        sa.cell(row=k, column=2, value=est[y]).fill = ASSUME
        sa.cell(row=k, column=3, value=f"=B{k}*11/9"); sa.cell(row=k, column=4, value=f"=B{k}*13/9")
        sa.cell(row=k, column=6, value="ESTIMATE - Band D back-cast at 5% p.a.; not verified")
    sa.cell(row=k, column=5, value=f"=D{k}-C{k}")
    sa.cell(row=k, column=7, value=days_A.get(y, diy[y])); sa.cell(row=k, column=8, value=diy[y])
    sa.cell(row=k, column=9, value=f"=E{k}*G{k}/H{k}"); sa.cell(row=k, column=10, value=f"=E{k}*{days_B.get(y, diy[y])}/H{k}")
    for j in (2, 3, 4, 5, 9, 10): sa.cell(row=k, column=j).number_format = '£#,##0.00'
sa.cell(row=22, column=1, value="Total to 31 March 2027").font = B
sa.cell(row=22, column=9, value="=SUM(I14:I21)").number_format = '£#,##0'; sa.cell(row=22, column=10, value="=SUM(J14:J21)").number_format = '£#,##0'
sa["A24"] = "Current (2026/27)"; sa["A24"].font = B
sa["A25"] = "Annual saving"; sa["D25"] = "=E21"; sa["D25"].number_format = '£#,##0.00'
sa["A26"] = "Monthly equivalent (/12)"; sa["D26"] = "=D25/12"; sa["D26"].number_format = '£#,##0.00'
sa["A27"] = "Per instalment if paid over 10 months"; sa["D27"] = "=D25/10"; sa["D27"].number_format = '£#,##0.00'
sa["A29"] = "Scenario A: band corrected from 11 Jan 2020 (reg 11(9) SI 2009/2270); refund to current owner limited to own liability (from purchase 26 Jun 2020 - assumed)."
sa["A30"] = "Scenario B: as A, but showing the whole period from 11 Jan 2020 (developer's period Jan-Jun 2020 would be refunded to whoever was liable)."
sa["A31"] = "Scenario C: no change (Band F confirmed) - saving £0. Refunds are calculated and paid by Cheshire East, net of discounts/reliefs; not guaranteed."

# ================================================================ 10. Five Strongest Comparables
fs = wb.create_sheet("Five Strongest Comparables", 9)
title(fs, "Five strongest lower-band (Band D/E) comparables, selected by band-blind score - with the strongest higher-band evidence for balance")
fcols = ["Rank", "Address", "Band", "Type", "EPC m2", "EPC sq ft", "% diff", "Era", "Distance (m)", "Latest sale", "Price", "Indexed Jun-20", "Band effective", "Improvement ind.", "Score", "Why comparable", "Weaknesses"]
header(fs, 5, fcols, [6, 36, 6, 16, 8, 8, 8, 24, 9, 11, 11, 12, 13, 9, 7, 50, 60])
for k, t in enumerate(top5, start=6):
    vals = [t["rank"], t["address"], t["band"], t["epc_type"], t["epc_area_m2"], f"=E{k}*10.7639", f"=E{k}/'Retrospective Valuation'!$B$6-1", t["era"], t["dist_m"],
            t.get("last_sale_date", ""), t.get("last_sale_price", ""), t.get("last_sale_adj_jun2020", ""), t.get("band_effective", ""), t.get("improvement_indicator", ""), t["score"], t["why"], t["weak"]]
    for j, v in enumerate(vals, 1):
        c = fs.cell(row=k, column=j, value=v); c.alignment = Alignment(wrap_text=True, vertical="top")
    for j, f in ((6, "#,##0"), (7, "0%"), (11, "£#,##0"), (12, "£#,##0")): fs.cell(row=k, column=j).number_format = f
r = 6 + len(top5) + 1
fs.cell(row=r, column=1, value="Strongest higher-band evidence (adverse) - same-street and recent new-build comparables").font = B
adverse = [("A1", "9 Riflemans Close, Wilmslow, SK9 6DU", "F", "Detached house", 121, "Built 2019 (Elan)", 0, "2019-12-16", 514995, "Identical size, same developer, same date - Band F"),
           ("A2", "8 Riflemans Close, Wilmslow, SK9 6DU", "F", "Detached house", 148, "Built 2020 (Elan)", 0, "2020-08-14", 599995, "Larger Elan house - Band F"),
           ]
for a in res.get("adverse_newbuild", []):
    adverse.append(("A%d" % (len(adverse) + 1), a["address"], a["band"], a["epc_type"], a["epc_area_m2"], a["era"], a["dist_m"], a.get("first_sale_date", ""), a.get("first_sale_price", ""), "Recent new-build of similar size nearby"))
r += 1
header(fs, r, ["Ref", "Address", "Band", "Type", "EPC m2", "Era", "Distance (m)", "New-build sale date", "Price", "Relevance"])
for a in adverse:
    r += 1
    for j, v in enumerate(a, 1): fs.cell(row=r, column=j, value=v)
    fs.cell(row=r, column=9).number_format = "£#,##0"
band_cf(fs, f"C6:C{r}")

# ================================================================ 11. Sources and Research Log
sl = wb.create_sheet("Sources and Research Log", 10)
title(sl, "Sources investigated and research log")
header(sl, 5, ["#", "Date accessed", "Category", "Source", "Search terms / query", "URL", "Outcome", "Data retrieved", "Limitations"], [4, 12, 22, 34, 40, 60, 14, 60, 60])
for k, row in enumerate(LOG, start=6):
    vals = [k - 5, ACCESSED] + list(row)
    for j, v in enumerate(vals, 1): sl.cell(row=k, column=j, value=v).alignment = Alignment(wrap_text=True, vertical="top")
sl.conditional_formatting.add(f"G6:G{5+len(LOG)}", FormulaRule(formula=['ISNUMBER(SEARCH("Unsuccessful",G6))+ISNUMBER(SEARCH("Not accessible",G6))'], fill=PatternFill("solid", fgColor="F8CBAD")))
sl.auto_filter.ref = f"A5:I{5+len(LOG)}"

# ================================================================ 12. Evidence Gaps
eg = wb.create_sheet("Evidence Gaps", 11)
title(eg, "Evidence gaps and next steps")
header(eg, 5, ["#", "Information required", "Importance", "How to obtain", "From whom"], [4, 60, 11, 70, 45])
for k, row in enumerate(GAPS, start=6):
    vals = [k - 5] + list(row)
    for j, v in enumerate(vals, 1): eg.cell(row=k, column=j, value=v).alignment = Alignment(wrap_text=True, vertical="top")
eg.conditional_formatting.add(f"C6:C{5+len(GAPS)}", CellIsRule(operator="equal", formula=['"High"'], fill=PatternFill("solid", fgColor="F8CBAD")))

# order sheets as specified
order = ["Executive Summary", "Subject Property", "Immediate Development Bandings", "Wider Council Tax Comparables", "Historical Trans 1989-1993",
         "Land Registry Transactions", "EPC and Floor Area Analysis", "Retrospective Valuation", "Sensitivity Analysis", "Five Strongest Comparables",
         "Sources and Research Log", "Evidence Gaps", "Index Data"]
wb._sheets = [wb[n] for n in order]
for ws in wb.worksheets:
    ws.sheet_view.showGridLines = False if ws.title in ("Executive Summary",) else True
# ================================================================ Wilmslow price index (owner request)
wi = wb.create_sheet("Wilmslow HPI")
title(wi, "Wilmslow house price growth 2010-2022, year on year (calendar-year averages)",
      "Wilmslow: repeat-sales index built from HMLR Price Paid Data (town = Wilmslow, category A). Cheshire East: UK HPI. No official index exists below local-authority level.")
wt = pd.read_csv(os.path.join(EV, "analysis", "wilmslow_index.csv"))
hdrs = ["Year", "Wilmslow sales (all)", "Wilmslow sales (detached)", "Wilmslow detached YoY % (repeat sales)", "Cheshire East detached YoY % (UK HPI)",
        "Wilmslow all types YoY % (repeat sales)", "Cheshire East all types YoY % (UK HPI)", "Wilmslow median detached £", "Wilmslow median all £"]
header(wi, 5, hdrs, [8, 12, 12, 18, 18, 18, 18, 16, 14])
for i, r in enumerate(wt.itertuples(), start=6):
    vals = [r.year, r.wilmslow_sales_all, r.wilmslow_sales_detached, r.wilmslow_repeat_sales_detached_yoy_pct, r.cheshire_east_hpi_detached_yoy_pct,
            r.wilmslow_repeat_sales_all_yoy_pct, r.cheshire_east_hpi_all_yoy_pct, r.wilmslow_median_detached, r.wilmslow_median_all]
    for j, v in enumerate(vals, start=1):
        c = wi.cell(row=i, column=j, value=v)
        if j in (8, 9): c.number_format = '"£"#,##0'
r0, r1 = 6, 5 + len(wt)
wi.cell(row=r1 + 1, column=1, value="Compound").font = Font(bold=True)
for j in (4, 5, 6, 7):
    col = get_column_letter(j)
    wi.cell(row=r1 + 1, column=j, value=f"=ROUND((EXP(SUMPRODUCT(LN(1+{col}{r0}:{col}{r1}/100)))-1)*100,1)").font = Font(bold=True)
wjs = json.load(open(os.path.join(EV, "analysis", "wilmslow_index.json")))
notes = [f"1995-2020: Wilmslow detached x{wjs['long_run_1995_2020']['wilmslow_repeat_detached']} vs Cheshire East detached x{wjs['long_run_1995_2020']['cheshire_east_detached']} (Wilmslow {wjs['long_run_1995_2020']['excess_factor']}x as much). Most of the gap arose 1995-2000.",
         f"Control: same method gives Macclesfield {wjs['control_towns_same_method']['macclesfield']['detached_1995_2020_vs_CE']} and Crewe {wjs['control_towns_same_method']['crewe']['detached_1995_2020_vs_CE']} relative to the CE index - the method does not overstate growth.",
         f"Repeat-sales pairs: {wjs['repeat_sales_pairs']['detached']:,} detached, {wjs['repeat_sales_pairs']['all']:,} all types. Medians are not mix-adjusted.",
         "Script: 11_Research_Scripts/wilmslow_index.py; levels 1995-2024 in 08_Supporting_Evidence/analysis/wilmslow_index_levels_1995_2024.csv"]
for k, t in enumerate(notes):
    wi.cell(row=r1 + 3 + k, column=1, value=t).font = Font(italic=True, size=9)

out = os.path.join(P, "02_Comparable_Evidence.xlsx"); wb.save(out); print("saved", out)
