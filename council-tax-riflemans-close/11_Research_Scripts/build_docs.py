"""Build the Word/PDF/TXT/CSV/MD deliverables from the analysis outputs."""
import os, csv, json, subprocess, shutil, datetime
import pandas as pd
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from common import *

res, sc, top5 = load()
S = res["subject"]; G = {(g["bridge"].split(" ")[0], g["new_build_premium_removed"]): g["indicative_1991_value"] for g in res["indexation_grid"]}
SR = res["scheme_relativity"]; RB = res["rate_bracket"]; RR = res["resale_relativity"]; AS = res["area_summary"]
UKB, ENB, NWB = G[("United", 0.0)], G[("England", 0.0)], G[("North", 0.0)]
LOW = min(G[("North", 0.0)], RB["subject_value_at_min_rate"]); BASE = round((UKB + SR["subject_implied_1991"]) / 2); HIGH = max(ENB, RB["subject_value_at_max_rate"])
BE = res["break_even_2020_price_for_band_E"]["United Kingdom (UK HPI, Apr-91 20.1 / Jan-95 19.6)"]
ADV = res.get("adverse_newbuild", []); LNB = res.get("lowband_newbuild", []); BIG = res.get("larger_or_more_valuable_in_lower_band", [])
est = ct_band_d_estimates()
def ctrow(y):
    if y in CT_VERIFIED: v = CT_VERIFIED[y]; return v["D"], v["E"], v["F"], True
    d = est[y]; return d, d * 11 / 9, d * 13 / 9, False
SAVE_NOW = CT_VERIFIED["2026/27"]["F"] - CT_VERIFIED["2026/27"]["E"]
daysA = {"2019/20": 0, "2020/21": 279}; diy = {"2019/20": 366, "2023/24": 366}
YEARS = ["2019/20", "2020/21", "2021/22", "2022/23", "2023/24", "2024/25", "2025/26", "2026/27"]
def saving(y, scen):
    d, e, f, _ = ctrow(y); n = diy.get(y, 365)
    days = (81 if y == "2019/20" else n) if scen == "B" else daysA.get(y, n)
    return (f - e) * days / n
TOT_A = sum(saving(y, "A") for y in YEARS); TOT_B = sum(saving(y, "B") for y in YEARS)
gbp = lambda v: f"£{v:,.0f}"; gbp2 = lambda v: f"£{v:,.2f}"
ASSESS = "WEAK"
TODAY = "12 December 2026"
same5 = [t for t in top5]
n_adv = len(ADV); n_lnb = len(LNB)

# ------------------------------------------------------------------ docx helpers
def new_doc(title_text):
    d = Document()
    st = d.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(10.5)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
    for s in ("Heading 1", "Heading 2", "Heading 3"):
        d.styles[s].font.name = "Calibri"; d.styles[s].font.color.rgb = RGBColor(0x1F, 0x38, 0x64)
    d.styles["Heading 1"].font.size = Pt(15); d.styles["Heading 2"].font.size = Pt(12.5); d.styles["Heading 3"].font.size = Pt(11)
    for sec in d.sections:
        sec.left_margin = sec.right_margin = Cm(2.2); sec.top_margin = sec.bottom_margin = Cm(2.0)
        fp = sec.footer.paragraphs[0]; fp.text = title_text + "  |  Draft for owner review - " + TODAY + "  |  Not a RICS valuation"
        fp.runs[0].font.size = Pt(7.5); fp.runs[0].font.color.rgb = RGBColor(0x59, 0x59, 0x59)
    return d

def p(d, text, bold=False, italic=False, size=None, color=None, align=None, space_after=4):
    para = d.add_paragraph(); r = para.add_run(text); r.bold = bold; r.italic = italic
    if size: r.font.size = Pt(size)
    if color: r.font.color.rgb = RGBColor(*color)
    if align == "c": para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.space_after = Pt(space_after)
    return para

def rich(d, parts, style=None):
    para = d.add_paragraph(style=style)
    for t, b in parts:
        r = para.add_run(t); r.bold = b
    para.paragraph_format.space_after = Pt(4); return para

def bl(d, text, level=0):
    para = d.add_paragraph(style="List Bullet" if level == 0 else "List Bullet 2")
    if isinstance(text, list):
        for t, b in text: r = para.add_run(t); r.bold = b
    else: para.add_run(text)
    para.paragraph_format.space_after = Pt(2); return para

def shade(cell, hexcol):
    tcPr = cell._tc.get_or_add_tcPr(); sh = OxmlElement("w:shd"); sh.set(qn("w:val"), "clear"); sh.set(qn("w:color"), "auto"); sh.set(qn("w:fill"), hexcol); tcPr.append(sh)

def table(d, header, rows, widths=None, size=8.5, band_col=None):
    t = d.add_table(rows=1, cols=len(header)); t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]; c.text = ""; r = c.paragraphs[0].add_run(str(h)); r.bold = True; r.font.size = Pt(size); r.font.color.rgb = RGBColor(255, 255, 255); shade(c, "1F3864")
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""; r = cells[i].paragraphs[0].add_run("" if v is None else str(v)); r.font.size = Pt(size)
            if band_col is not None and i == band_col and str(v) in "DEFG" and str(v):
                shade(cells[i], {"D": "BDD7EE", "E": "C6EFCE", "F": "FFEB9C", "G": "F8CBAD"}[str(v)])
    if widths:
        t.autofit = False
        tblPr = t._tbl.tblPr; lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); tblPr.append(lay)
        for i, w in enumerate(widths): t.columns[i].width = Cm(w)
        for row in t.rows:
            for i, w in enumerate(widths): row.cells[i].width = Cm(w)
    d.add_paragraph().paragraph_format.space_after = Pt(2)
    return t

def to_pdf(docx_path, pdf_name=None):
    outdir = os.path.dirname(docx_path)
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", outdir, docx_path], check=True, capture_output=True, timeout=240)
    pdf = os.path.splitext(docx_path)[0] + ".pdf"
    if pdf_name:
        shutil.move(pdf, os.path.join(outdir, pdf_name))
        return os.path.join(outdir, pdf_name)
    return pdf

street = sorted(res["street"], key=lambda s: int(s["no"]))
def street_rows():
    out = []
    for s in street:
        fp = f'{gbp(s["first_price"])} ({s["first_date"]}, {"new" if s.get("first_new") == "Y" else "resale"}, cat. {s.get("first_cat")})' if s.get("first_price") else "-"
        out.append([s["no"], s["epc_type"], s["epc_area_m2"], s["epc_area_sqft"], s["band"], s["band_effective"], s["improvement_indicator"], fp])
    return out

# ================================================================== REPORT
def build_report():
    d = new_doc("6 Riflemans Close - Council Tax band evidence report")
    p(d, "RETROSPECTIVE VALUATION EVIDENCE REPORT", bold=True, size=18, color=(0x1F, 0x38, 0x64), space_after=2)
    p(d, "Council Tax banding investigation - Band F (current) v Band E (proposed)", size=13, space_after=10)
    table(d, ["Item", "Detail"], [
        ["Subject property", "6 Riflemans Close, Wilmslow, Cheshire SK9 6DU"],
        ["Billing authority / parish", "Cheshire East Council / Wilmslow Town Council"],
        ["VOA local authority reference", "20115916500609"],
        ["Current band (effective date)", "F (11 January 2020); improvement indicator: No"],
        ["Antecedent valuation date", "1 April 1991 (LGFA 1992 s.21(2A); SI 1992/550 reg 6)"],
        ["Report date / data retrieved", TODAY],
        ["Status", "DRAFT for review and approval by the property owner. Not submitted."],
    ], widths=[5, 11.5], size=9.5)
    p(d, "Important: this report is a research and evidence document compiled from public registers. It is not a RICS Red Book valuation, has not been prepared, inspected or signed by a "
         "Chartered Surveyor or Registered Valuer, and should not be described as such. No internal or external inspection was made. Figures described as 'indicative' are analytical cross-checks, "
         "not opinions of value for any other purpose.", italic=True, size=9, color=(0x59, 0x59, 0x59))

    d.add_heading("1. Executive summary", 1)
    rich(d, [("Overall assessment: ", True), (f"{ASSESS}. ", True), ("The evidence does not reliably demonstrate that the subject's value at 1 April 1991 was £120,000 or less. "
             "On the balance of the evidence, Band F is more likely than not to be confirmed if challenged.", False)])
    for b in [
        [("The subject is not a pre-1991 house. ", True), ("It is a 120 m2 (EPC) detached house built by Elan Homes in 2019-20, entered in the list at Band F from 11 January 2020 and sold new on 26 June 2020 for £505,495 (HMLR).", False)],
        [("The single most comparable dwelling is in Band F. ", True), ("No. 9 Riflemans Close - same scheme, same developer, 121 m2, sold new in December 2019 for £514,995 - is Band F. No. 8 (148 m2) is also F; the four largest houses (164-168 m2) are G.", False)],
        [("Lower-band evidence exists but is mixed in quality. ", True), (f"Nos 12 and 14 Riflemans Close are 131 m2 detached bungalows entered at Band E in 2026 (different type and builder). Across c.1.7 km, {n_lnb} detached dwellings of 100-150 m2 entered or re-entered the list since 2015 at Band D/E, against {n_adv} similar dwellings banded F/G (excluding Riflemans Close). Several Band E houses are larger, and some sold for more, than the subject.", False)],
        [("Value cross-checks point to Band F. ", True), (f"Indexing the subject's own 2020 price back to April 1991 gives {gbp(UKB)}-{gbp(ENB)} (UK HPI; secondary evidence only). The VOA's own F/G split within the scheme implies an E/F boundary of about {gbp(SR['implied_EF_threshold_jun2020'])} in June 2020 new-build prices; the subject sold {SR['subject_margin_over_EF_threshold_pct']}% above that. Only scenarios combining an unverified North West 1991-95 adjustment with a new-build-premium deduction fall below £120,000.", False)],
        [("No 1989-93 transactional evidence was obtainable ", True), ("from public sources; this gap cannot be closed without archive research or disclosure by the VOA.", False)],
        [("Procedure: ", True), ("the six-month windows for a formal proposal appear to have expired (unless the current taxpayer became liable within the last six months), so the route is a discretionary band review, with no right of appeal to the Valuation Tribunal.", False)],
        [("Financial stake: ", True), (f"{gbp2(SAVE_NOW)} a year at 2026/27 Wilmslow rates; if corrected back to the original entry date the refund to the current owner could be of the order of {gbp(TOT_A)} (part-estimated). Not guaranteed.", False)],
    ]: bl(d, b)
    rich(d, [("Recommendation: ", True), ("do not submit yet. Obtain further evidence first (Section 14), in particular: confirmation of the subject's accommodation and that it is unaltered; the planning history and specification of the recently banded Band E houses relied on; and sale prices for Nos 12 and 14. "
             "If that work confirms several genuinely new, similar-size detached houses in Band E nearby, a band review is a low-cost, low-risk option with a modest prospect of success.", False)])

    d.add_heading("2. Purpose and scope", 1)
    p(d, "To test objectively whether the existing Band F assessment of 6 Riflemans Close is correct, i.e. whether its hypothetical open-market value at 1 April 1991, on the statutory assumptions, would have exceeded £120,000; "
         "to identify evidence for and against a reduction to Band E; and to prepare draft challenge documents for the owner's consideration. Affordability, hardship and dissatisfaction with charges are not grounds and have not been relied upon.")

    d.add_heading("3. Subject property", 1)
    table(d, ["Attribute", "Finding", "Status"], [
        ["Address / postcode", "6 Riflemans Close, Wilmslow SK9 6DU (cul-de-sac off Moor Lane, South Wilmslow; ward Wilmslow West and Chorley)", "Verified"],
        ["Type / tenure", "Detached house, freehold", "Verified (EPC, HMLR)"],
        ["Developer / scheme", "Elan Homes (agents' particulars for Nos 8 and others state 'built by Elan Homes in 2020'). Scheme name and consent not confirmed - Elan's Moor Lane schemes were marketed as 'The Larches' and 'Lindow Fields'; Cheshire East 16/1560M (Ned Yates Nurseries, 14 dwellings, Elan Homes) is a candidate", "Developer: reasonable assumption; scheme: unverified"],
        ["Completion", "c. late 2019 - early 2020 (band effective 11 Jan 2020; EPC 26 Mar 2020; sold new 26 Jun 2020)", "Verified (dates)"],
        ["Floor area", "120 m2 / 1,292 sq ft EPC total floor area. No verified GIA; EPC area used consistently for all comparisons. Owner states the 120 m2 includes the integral garage; under SAP conventions an unheated integral garage is normally excluded, so the basis needs checking against the Elan floorplan (see Section 7)", "Verified (EPC measure); garage basis disputed"],
        ["EPC", "B (84), potential A (93)", "Verified"],
        ["Bedrooms / bathrooms / storeys", "4 bedrooms (owner, Dec 2026); bathrooms not confirmed; two storeys assumed", "Bedrooms: owner-confirmed"],
        ["Garage / parking / plot", "Integral garage (owner, Dec 2026); parking and plot not confirmed", "Garage: owner-confirmed"],
        ["House type / floor plans", "Elan 'Southwold' 4-bed detached with integral single garage (reservation agreement). No floor plan or published floor area obtained (Elan website and portals blocked to this research; Cheshire East portal under maintenance)", "House type: owner document; floor plan unavailable"],
        ["Purchase", "£505,495, 26 June 2020, new build, standard price paid (category A). Reservation 8 Dec 2019 (plot 9, Lindow Field): headline £514,995 reduced to £505,495; Elan to contribute up to £15,274 towards SDLT and up to £10,000 towards deposit; Help to Buy. Net effective price c.£480,221 if contributions paid in full", "Price verified (HMLR); incentives from owner-supplied reservation documents (amounts paid to be confirmed)"],
        ["Alterations", "VOA improvement indicator 'No'; planning history not checked", "Partly verified"],
    ], widths=[4, 9.5, 3], size=8.5)

    d.add_heading("4. Statutory valuation framework", 1)
    for t in [
        [("Bands. ", True), ("LGFA 1992 s.5(2): Band E - over £88,000 up to £120,000; Band F - over £120,000 up to £160,000.", False)],
        [("Valuation date. ", True), ("Valuations are made by reference to 1 April 1991 (LGFA 1992 s.21(2), (2A)(a)).", False)],
        [("Basis. ", True), ("SI 1992/550 reg 6(1): the amount the dwelling might reasonably have been expected to realise if sold in the open market by a willing vendor on 1 April 1991, assuming (reg 6(2)) vacant possession; freehold; free of incumbrances; size, layout and character and the physical state of the locality as at the relevant date; reasonable repair; use restricted to a private dwelling; no development value beyond permitted development.", False)],
        [("Post-1991 dwellings. ", True), ("A dwelling built after 1991 is valued as if it had existed, in its current physical state and locality, on 1 April 1991. In practice the VOA bands new dwellings by reference to the established bandings ('tone of the list') of comparable dwellings - Domblides v Listing Officer [2008] EWHC 3271 (Admin), cited in the VOA Council Tax Manual Practice Note 1 para 4.16. GOV.UK states the VOA does not use house price indices.", False)],
        [("Extensions / improvements. ", True), ("A material increase in value is reflected only after a 'relevant transaction' (sale) - SI 2009/2270 reg 3(1)(a)(i); the improvement indicator flags this.", False)],
        [("Proposal v band review. ", True), ("A formal proposal may be made within six months of becoming the taxpayer (SI 2009/2270 reg 4(4)-(5)) or of a VOA alteration notice (reg 4(6)), or on a material change. Otherwise the VOA may still alter the list if satisfied a different band should have been determined (reg 3(1)(b)) - the 'band review' route on GOV.UK. Band reviews carry no appeal right; proposals do (VTE, normally within 3 months of the decision).", False)],
        [("Effective date. ", True), ("An alteration correcting an inaccuracy arising in a previous alteration (here the 2020 entry of a new dwelling) takes effect from the day the previous alteration had effect - SI 2009/2270 reg 11(9)(a); otherwise from the day the list became inaccurate - reg 11(9)(b). On either reading, a successful reduction should date from 11 January 2020, subject to the VOA's decision. Refunds are paid by Cheshire East to whoever was liable for each period.", False)],
        [("Evidence. ", True), ("GOV.UK asks for up to five similar properties in a lower band (same type, size, age, style and design; same street or estate in towns) and/or sales between 1 April 1989 and 31 March 1993. Average house price data is 'not strong evidence'.", False)],
    ]: bl(d, t)
    p(d, "Applicability to the subject: the entry was made from 11 January 2020 and the owner appears to have bought in June 2020; both six-month windows have therefore expired unless the current taxpayer (e.g. a new owner or tenant) became liable within the last six months. A band review is the available route; a formal proposal would become available on a change of taxpayer, a VOA alteration of the subject's entry, or a material change in the locality.", italic=True, size=9.5)

    d.add_heading("5. Research methodology", 1)
    for t in ["Official registers queried by reusable scripts (11_Research_Scripts): VOA 'Check your Council Tax band' search and property pages; GOV.UK EPC register; HM Land Registry Price Paid Data; UK HPI; legislation.gov.uk; GOV.UK content API; Cheshire East charge schedules.",
              "Staged geographic search: Riflemans Close (all 13 dwellings) -> every postcode with a centroid within 1.7 km (c.1.06 miles) of SK9 6DU: 327 postcodes, 4,256 dwelling records. EPC detail captured for Band D-H addresses; VOA effective date and improvement indicator captured for detached dwellings of 90-155 m2.",
              "Build era inferred from HMLR new-build sales, or from VOA list-entry dates after 1993 where the improvement indicator is 'No' (a proxy - a later entry date can also indicate a replacement dwelling or a re-entry after works).",
              "Band-blind comparable scoring (type 25, size 25, age 20, proximity 15, evidence 10, same developer 5); Council Tax band is never an input.",
              "Value cross-checks: (1) indexation of the subject's own sale with UK HPI; (2) relativity implied by the VOA's own F/G split within the scheme; (3) 1991 £/m2 bracket from banded floor areas; (4) relative market positioning against Band E and F resales 2018-23.",
              "Full log of sources, search terms, URLs, outcomes and limitations: 09_Research_Log.csv and the workbook 'Sources and Research Log'."]:
        bl(d, t)

    d.add_heading("6. Comparable evidence", 1)
    d.add_heading("6.1 Riflemans Close - every dwelling", 2)
    table(d, ["No.", "Type (EPC)", "m2", "sq ft", "Band", "Effective", "Impr.", "First recorded sale (HMLR)"], street_rows(), widths=[1, 2.8, 1, 1.2, 1.1, 2.6, 1.1, 5.7], size=8, band_col=4)
    p(d, "Nos 1, 3, 5 and 7 are affordable / shared-ownership semi-detached houses (category B sales). Nos 12 and 14 are detached bungalows completed in 2026; their HMLR records are category B 'other' transactions (2021 £167,000; 2025 £482,500 and £610,000), which are not standard market sales of the finished dwellings. No. 13 is not used.", size=9)
    d.add_picture(os.path.join(AN, "area_vs_band.png"), width=Cm(15.5))
    d.add_heading("6.2 Five strongest lower-band comparables (selected band-blind)", 2)
    p(d, "Selection rule: the best same-street lower-band dwelling first (GOV.UK priority), then the highest band-blind scores among Band E dwellings, excluding records where HMLR and EPC disagree on property type or the improvement indicator is 'Yes'.", size=9)
    table(d, ["#", "Address", "Band", "Type", "m2", "vs subj.", "Era", "Dist.", "Score"],
          [[t["rank"], t["address"], t["band"], t["epc_type"], int(t["epc_area_m2"]), f'{t["area_diff_pct"]:+.0f}%', t["era"], f'{t["dist_m"]} m', t["score"]] for t in top5],
          widths=[0.6, 4.6, 1, 2.4, 0.9, 1.3, 3.6, 1.3, 1.1], size=8, band_col=2)
    for t in top5:
        bl(d, [(f'C{t["rank"]} {t["address"]}: ', True), (t["why"] + " Weaknesses: " + t["weak"], False)])
    d.add_heading("6.3 Side-by-side: subject v strongest comparables", 2)
    hdr = ["Attribute", "Subject (No. 6)"] + [f"C{t['rank']}" for t in top5[:4]]
    rows = [["Address", "6 Riflemans Close"] + [t["address"].split(",")[0] for t in top5[:4]],
            ["Band", "F"] + [t["band"] for t in top5[:4]],
            ["Type", "Detached house"] + [t["epc_type"] for t in top5[:4]],
            ["EPC m2", "120"] + [str(int(t["epc_area_m2"])) for t in top5[:4]],
            ["Era", "Built 2019-20 (Elan)"] + [t["era"].replace(" (VOA list entry date)", "*") for t in top5[:4]],
            ["Distance", "-"] + [f'{t["dist_m"]} m' for t in top5[:4]],
            ["Latest HMLR sale", "£505,495 (Jun 2020, new)"] + [f'{gbp(t["last_sale_price"])} ({str(t["last_sale_date"])[:7]})' if t.get("last_sale_price") else "-" for t in top5[:4]],
            ["Bedrooms / garage / plot", "4 bed; integral garage (owner)"] + ["Not verified"] * len(top5[:4])]
    table(d, hdr, rows, size=8)
    p(d, "* era inferred from VOA list-entry date (unverified). Photographs, floor plans and sales particulars of comparables are not reproduced: they are third-party copyright and were not obtained; see Evidence Gaps.", size=8.5, italic=True)
    d.add_heading("6.4 Larger or more valuable dwellings in Band E (inconsistency evidence)", 2)
    p(d, "Detached dwellings of at least 120 m2 in Band D/E that were either entered/re-entered since 2015, or resold since 2018 (market sales) at a time-adjusted price at or above the subject's £505,495:", size=9.5)
    table(d, ["Address", "Band", "m2", "Era / basis", "Dist.", "Latest sale", "Adj. to Jun-20"],
          [[b["address"], b["band"], int(b["epc_area_m2"]), b["era"].replace(" (VOA list entry date)", "*"), f'{b["dist_m"]} m',
            (f'{gbp(b["last_sale_price"])} {str(b["last_sale_date"])[:7]}' + ("" if b.get("last_sale_category") == "A" else " (non-market, cat. B)")) if b.get("last_sale_price") else "-",
            gbp(b["last_sale_adj_jun2020"]) if (b.get("last_sale_adj_jun2020") and b.get("last_sale_category") == "A" and str(b.get("last_sale_date")) >= "2018") else "n/a"] for b in BIG],
          widths=[5, 1, 1, 3.6, 1.4, 3, 2], size=7.5, band_col=1)
    p(d, "Caution: most of these are older houses whose current size and value may reflect post-1993 extensions or improvements not yet reflected in their band, and current prices do not show 1991 relativities. The VOA is likely to treat any genuine under-banding as an error in those entries rather than a reason to lower the subject.", size=9, italic=True)
    d.add_heading("6.5 Higher-band evidence (adverse)", 2)
    table(d, ["Address", "Band", "m2", "Era", "Dist.", "New-build / first sale"],
          [["9 Riflemans Close (same scheme)", "F", 121, "Built 2019 (Elan)", "0 m", "£514,995 Dec 2019"], ["8 Riflemans Close (same scheme)", "F", 148, "Built 2020 (Elan)", "0 m", "£599,995 Aug 2020"]] +
          [[a["address"], a["band"], int(a["epc_area_m2"]), a["era"].replace(" (VOA list entry date)", "*").replace(" (HMLR new-build sale)", ""), f'{a["dist_m"]} m', (f'{gbp(a["first_sale_price"])} {str(a["first_sale_date"])[:7]}' if a.get("first_sale_price") else "-")] for a in ADV[:14]],
          widths=[5.5, 1, 1, 3.6, 1.4, 4], size=7.5, band_col=1)

    d.add_heading("7. Analysis of banding consistency", 1)
    for t in [
        [("Within the scheme the bandings are internally consistent. ", True), ("Houses of 120-121 m2 (Nos 6 and 9) and 148 m2 (No. 8) are F; 164-168 m2 houses are G. The subject sits at the bottom of the F group, with an identical-sized neighbour in F. A VOA caseworker will treat No. 9 as the primary comparable.", False)],
        [("Same-street Band E evidence is a different product. ", True), ("Nos 12 and 14 are larger (131 m2) but are bungalows, not part of the Elan scheme, built six years later, and were banded only in 2026. GOV.UK guidance asks for the same type. Their E bandings may also be reviewed by the VOA if relied on.", False)],
        [("Recent new-build tone in the wider area favours F. ", True), (f"Of detached dwellings of 100-150 m2 entered or re-entered since 2015 within c.1.7 km, {n_adv} (excluding Riflemans Close) are F or G - including 104 and 106 Moor Lane (139 m2, sold new £560,996, F, 221 m away), 25 and 27 Sunnybank Drive (123 m2, F) and 15 Links Road (121 m2, F) - against {n_lnb} at D/E (including Nos 12 and 14).", False)],
        [("There are genuine anomalies. ", True), ("36 Sunnybank Drive (148 m2, Band E, entered 2022) sold for £901,000 in June 2022 while its 123 m2 neighbours Nos 25 and 27 are F; 22 Princess Road (142 m2, entered 2018) and 81A Gravel Lane (146 m2, entered 2016) are E. These support an argument that the tone for modern detached houses of this size is not uniformly F - but they are a minority and their build history is unverified.", False)],
        [("Older stock. ", True), (f"Among all detached dwellings of 100-145 m2 in the survey: " + ", ".join(f"Band {k} {v}" for k, v in sorted(AS['band_counts_detached_100_145m2'].items())) + ". Pre-1994 houses of the subject's size are frequently Band E, but differ in age, style and specification, and their EPC areas may include later extensions not reflected in the band.", False)],
    ]: bl(d, t)

    d.add_heading("8. Historical transactional evidence (1 April 1989 - 31 March 1993)", 1)
    p(d, "No verified completed sales from the relevant period were obtained. HMLR Price Paid Data starts in January 1995; local newspaper archives (Wilmslow Express, Manchester Evening News property pages via the British Newspaper Archive) and Cheshire Archives are subscription or offline sources not reachable from the research environment; general web searches returned only current listings; the Valuation Tribunal site search returned no Wilmslow banding decisions. "
         "No asking price or retrospective estimate has been presented as a transaction. The subject itself did not exist in 1989-93. The VOA holds the sales evidence used to establish the 1993 list and can be asked to disclose the property-specific evidence relied on.")

    d.add_heading("9. Retrospective valuation analysis (indicative cross-checks only)", 1)
    p(d, "Method 1 - indexation of the subject's own sale. Indicative 1991 value = £505,495 x (Cheshire East detached index Jan-1995 21.9 / Jun-2020 80.2) x (national index Apr-1991 / Jan-1995). "
         "No local or regional UK HPI series exists before 1995, so the 1991-95 step uses the England (18.3/17.6) or UK (20.1/19.6) series, with a North West sensitivity (0.93, unverified) reflecting that northern prices did not fall in the early-1990s downturn as southern prices did.", size=9.5)
    table(d, ["Bridge 1991-95", "Factor", "No new-build deduction", "Less 10%", "Less 15%"],
          [[b, f'{g:.4f}', gbp(G[(b.split()[0], 0.0)]), gbp(G[(b.split()[0], 0.1)]), gbp(G[(b.split()[0], 0.15)])] for b, g in
           [("England", res["indices"]["bridges"]["England (UK HPI, Apr-91 18.3 / Jan-95 17.6)"]), ("United Kingdom", res["indices"]["bridges"]["United Kingdom (UK HPI, Apr-91 20.1 / Jan-95 19.6)"]), ("North West (assumed)", 0.93)]],
          size=8.5)
    p(d, f"Break-even: on the UK bridge the subject would fall into Band E only if its June 2020 value had been {gbp(BE)} or less (it sold for £505,495). Removing a new-build premium is arguable: reg 6 values the dwelling in its state at the relevant date (new), so the base case makes no deduction.", size=9.5)
    p(d, f"Incentives sensitivity. The reservation documents show the £505,495 was itself a £9,500 reduction from the £514,995 headline, and that Elan offered up to £15,274 towards SDLT (the full standard SDLT) and up to £10,000 towards the deposit. If paid in full, the net effective price was c.£480,221 (-5.0%). Indexed on the same basis: England bridge {gbp(480221*0.28393)}, UK bridge {gbp(480221*0.28003)}, North West sensitivity {gbp(480221*128372/505495)} - all still Band F; the net price remains {480221/BE-1:.1%} above the UK-bridge break-even of {gbp(BE)}. Only the unverified North West bridge combined with a new-build deduction brings it into Band E. The VOA compares against other new-build prices that will also have carried incentives, so this narrows the margin rather than changing the conclusion. The identical £514,995 headline for No. 9 (121 m2, Band F) indicates it is very probably the same Southwold house type, which reinforces it as the closest comparable.", size=9.5)
    p(d, f"Method 2 - relativity implied by the VOA's own bandings. Indexed to June 2020, the dearest Band F new-build sale in the scheme (No. 8, {gbp(SR['highest_F_adj'])}) and the cheapest Band G (No. 2, {gbp(SR['lowest_G_adj'])}) bracket the £160,000 boundary, implying 1991 value / 2020 price of about {SR['implied_ratio_1991_per_2020']:.3f}. "
         f"That puts the E/F boundary at about {gbp(SR['implied_EF_threshold_jun2020'])} in June 2020 new-build prices; the subject (£505,495) is {SR['subject_margin_over_EF_threshold_pct']}% above it, equivalent to c.{gbp(SR['subject_implied_1991'])} in 1991. The overlap (a cheaper house in G than the dearest in F) shows size, not price alone, drove the split.", size=9.5)
    p(d, f"Method 3 - 1991 rate bracket. If the 148 m2 No. 8 is worth no more than £160,000 and the 164 m2 No. 4 more than £160,000, the implied 1991 rate lies between £{RB['min_rate_per_m2_implied_by_G']:,} and £{RB['max_rate_per_m2_implied_by_F']:,}/m2, giving the subject {gbp(RB['subject_value_at_min_rate'])}-{gbp(RB['subject_value_at_max_rate'])}. "
         "This straddles £120,000, but assumes value is strictly proportional to area; smaller houses normally carry a higher rate per m2, which pushes the subject towards the upper figure.", size=9.5)
    p(d, f"Garage and floor-area basis. The owner states that the 120 m2 includes the integral garage. If so, the living area would be c.103 m2 (assuming a single integral garage of c.17 m2 - an assumption), and Method 3 applied to 103 m2 would give c.{gbp(RB['subject_value_at_min_rate']*103/120)}-{gbp(RB['subject_value_at_max_rate']*103/120)}. That adjustment is only valid if the comparables' areas are on a different basis, and the evidence points the other way: the EPCs for Nos 6, 8 and 9 are all on-construction SAP assessments by the same Elmhurst-accredited practice (Nos 6 and 8 by the same assessor), so whatever garage treatment applies to No. 6 applies equally to Nos 8 and 9. Within the scheme the comparison with No. 9 (121 m2, Band F) is like-for-like either way. SAP conventions normally exclude an unheated integral garage, which suggests the 120 m2 is living area only. Methods 1, 2 and 4 rest on price, not area, and are unaffected.", size=9.5)
    p(d, f"Method 4 - relative market positioning (post-1995 data; not qualifying evidence). Band E detached houses resold 2018-23 within the survey: median time-adjusted price {gbp(RR['bandE_median_adj'])} (n={RR['bandE_count']}); Band F: {gbp(RR['bandF_median_adj'])} (n={RR['bandF_count']}). "
         f"The subject's £505,495 (including any new-build premium) sits between the two; {len(RR['bandE_at_or_above_subject'])} Band E houses sold at or above it.", size=9.5)
    table(d, ["Scenario", "Indicative 1991 value", "Band", "Basis"], [
        ["Low", gbp(LOW), "E" if LOW <= 120000 else "F", "Strict-proportionality rate bracket / unverified NW bridge"],
        ["Base", gbp(BASE), "F", "Average of UK-bridge indexation and VOA scheme relativity"],
        ["High", gbp(HIGH), "F", "England bridge, no deduction"]], size=9)
    p(d, f"Conclusion: the reasonable range straddles the £120,000 threshold only at its low end; the base case ({gbp(BASE)}) is c.{gbp(BASE-120000)} above it. These are not valuations acceptable to the VOA, which states it does not use house price indices.", bold=True, size=9.5)

    d.add_heading("10. Sensitivity testing", 1)
    for t in [f"Every indexation cell using the England or UK bridge is Band F; with a 15% new-build deduction the UK-bridge figure ({gbp(G[('United', 0.15)])}) is only marginally above £120,000.",
              f"Band E is reached only with the unverified North West bridge plus at least a 10% deduction ({gbp(G[('North', 0.1)])}).",
              "Method 2 is insensitive to the 1991-95 bridge because it is calibrated to the VOA's own decisions on the same scheme in the same year.",
              "The case is far more sensitive to evidence quality (whether the anomalous Band E entries are genuinely comparable new houses) than to valuation inputs."]:
        bl(d, t)

    d.add_heading("11. Counterarguments", 1)
    d.add_heading("Against a reduction (likely VOA position)", 3)
    for t in ["No. 9 is the same developer, scheme, date and size, and is Band F; No. 8 is F; this is the strongest comparable evidence available and it supports the current band.",
              f"Recent new-build tone nearby is predominantly F for 120-150 m2 detached houses ({n_adv} examples).",
              "Nos 12 and 14 are bungalows of a different builder, character and date; an apparent under-assessment there would be corrected, not extended.",
              "Older Band E houses are of different age, design and specification; their current values reflect post-1993 improvements and changed relativities.",
              "No 1989-93 sales evidence supports £120,000 or less."]:
        bl(d, t)
    d.add_heading("For a reduction (owner's best case)", 3)
    for t in ["Two larger detached dwellings on the same street are Band E.",
              "Several modern or rebuilt detached houses of equal or greater size within 0.5-0.8 miles have been banded E since 2016 (e.g. 94 Wingfield Avenue, 1 South Oak Lane, 22 Princess Road, 81A Gravel Lane, 36 Sunnybank Drive), some selling for more than the subject.",
              "The subject is the smallest Elan house and sits at the bottom of the F group; the rate-bracket analysis shows it could plausibly fall either side of £120,000.",
              "The subject's price sits between the median Band E and Band F resale values nearby and includes a new-build premium; net of developer incentives (SDLT and deposit contributions) the effective price was c.£480,221."]:
        bl(d, t)
    d.add_heading("Risk assessment", 3)
    p(d, "Risk that Band F is confirmed: high. Risk of an increase to Band G: very low (the VOA can correct an under-assessment, but No. 9 at the same size is F; any increase would normally take effect only from the date of alteration under reg 11(8)). Third-party risk: relying on Nos 12, 14 or 36 Sunnybank Drive may prompt the VOA to review those entries.")

    d.add_heading("12. Evidence limitations", 1)
    for t in ["No inspection. Subject: 4 bedrooms and integral garage confirmed by the owner; bathrooms, plot, specification, condition and whether the EPC area includes the garage are unverified. Comparables' accommodation is unverified.",
              "EPC 'total floor area' is not a RICS GIA; older houses' EPCs may post-date extensions.",
              "Build era for some comparables inferred from VOA list-entry dates.",
              "Postcode-centroid distances; all dwellings in a postcode share one point.",
              "No 1989-93 sales; indices are secondary and not accepted by the VOA as strong evidence.",
              "Planning portal unavailable; developer brochure, house type and consent not confirmed.",
              "Council Tax charges for 2019/20-2023/24 estimated (Band D back-cast at 5% a year)."]:
        bl(d, t)

    d.add_heading("13. Financial implications", 1)
    rows = []
    for y in YEARS:
        dd, e, f, ver = ctrow(y)
        rows.append([y, gbp2(dd), gbp2(e), gbp2(f), gbp2(f - e), gbp2(saving(y, "A")), gbp2(saving(y, "B")), "Verified" if ver else "Estimate"])
    rows.append(["Total to 31 Mar 2027", "", "", "", "", gbp(TOT_A), gbp(TOT_B), ""])
    table(d, ["Year", "Band D", "Band E", "Band F", "F-E", "Scenario A*", "Scenario B**", "Status"], rows, size=8)
    p(d, f"Wilmslow Town Council area totals (Cheshire East, police, fire and town council). Current annual saving {gbp2(SAVE_NOW)} (monthly equivalent {gbp2(SAVE_NOW/12)}; {gbp2(SAVE_NOW/10)} per instalment over ten). "
         "* Scenario A: correction from 11 January 2020, refund limited to the current owner's liability from purchase (26 June 2020 - assumed). ** Scenario B: whole period from 11 January 2020 (developer's period refunded to the developer). "
         "Scenario C: Band F confirmed - nil. The effective date and any refund are for the VOA and Cheshire East under SI 2009/2270 reg 11; refunds are net of any discounts and are not guaranteed.", size=9)

    d.add_heading("14. Reasoned conclusion and recommendation", 1)
    p(d, f"The current Band F assessment is consistent with the VOA's banding of the same Elan scheme, including an identical-sized house (No. 9), and with the prevailing tone for recent detached houses of 120-150 m2 in South Wilmslow. The value cross-checks place the subject's April 1991 value at about {gbp(BASE)} in the base case - within Band F, c.{gbp(BASE-120000)} above the Band E ceiling. "
         "Lower-band evidence exists (Nos 12 and 14; a minority of recently banded larger houses in Band E) but is either a different property type or of unverified history, and is likely to be treated as anomalous.")
    rich(d, [("Assessment: WEAK. ", True), ("Recommendation: obtain further evidence before deciding; do not submit the band review in its current form.", True)])
    for t in ["Owner to provide the Elan floorplan/brochure (to settle whether the 120 m2 includes the integral garage), confirm bathrooms, plot and that no alterations have been made (including no garage conversion); and confirm the date they became liable (if within six months, a formal proposal with appeal rights is available).",
              "Check planning histories for 94 Wingfield Avenue, 1 South Oak Lane, 22 Princess Road, 81A Gravel Lane, 36 Sunnybank Drive and 18 Beech Grove: if they are new or replacement houses of comparable specification, the case strengthens.",
              "Monitor HMLR for the first market sales of Nos 12 and 14 Riflemans Close; a sale at or above the subject's indexed value while banded E would be the strongest same-street inconsistency evidence.",
              "Ask the VOA (informally or via the review) for the comparables and sales evidence used to band Nos 6 and 9.",
              "Re-assess after this work. If the evidence firms up, submit the prepared band review (05) or online text (06); the cost is nil and the downside risk is low."]:
        bl(d, t)

    d.add_heading("Appendix A - Map", 1)
    d.add_picture(os.path.join(AN, "map_inner.png"), width=Cm(16.5))
    d.add_picture(os.path.join(AN, "map_wide.png"), width=Cm(16.5))
    d.add_heading("Appendix B - Top 25 comparables by band-blind score (all bands)", 1)
    t25 = sc.sort_values(["score", "dist_m"], ascending=[False, True]).head(25)
    table(d, ["Address", "Band", "Type", "m2", "Era", "Dist.", "Score"],
          [[r["address"], r["band"], r["epc_type"], int(r["epc_area_m2"]), str(r["era"]).replace(" (VOA list entry date)", "*").replace(" (HMLR new-build sale)", ""), f'{int(r["dist_m"])} m', r["score"]] for _, r in t25.iterrows()],
          widths=[5.6, 1, 2.6, 1, 3.4, 1.4, 1.2], size=7.5, band_col=1)
    d.add_heading("Appendix C - Key sources", 1)
    for row in LOG:
        bl(d, f"{row[1]} - {row[3]} ({row[4]}; accessed {ACCESSED})")
    out = os.path.join(P, "03_Retrospective_Valuation_Report.docx"); d.save(out)
    to_pdf(out, "04_Retrospective_Valuation_Report.pdf"); print("report done")

# ================================================================== EXECUTIVE SUMMARY
def build_exec():
    d = new_doc("6 Riflemans Close - Executive summary")
    p(d, "EXECUTIVE SUMMARY", bold=True, size=16, color=(0x1F, 0x38, 0x64), space_after=0)
    p(d, "Council Tax band investigation - 6 Riflemans Close, Wilmslow SK9 6DU (Cheshire East)", size=12)
    p(d, f"{TODAY}. Draft for owner review. Research document - not a RICS valuation.", italic=True, size=9, color=(0x59, 0x59, 0x59))
    table(d, ["Item", "Finding"], [
        ["Current band", "F (from 11 Jan 2020); improvement indicator No"],
        ["Proposed band", "E (1 April 1991 value over £88,000, up to £120,000)"],
        ["Property", "Detached house, 120 m2 EPC (1,292 sq ft), built 2019-20 by Elan Homes; sold new £505,495 (26 Jun 2020)"],
        ["Overall assessment", "WEAK"],
        ["Recommendation", "Obtain further evidence before deciding; do not submit yet"],
        ["Route", "Discretionary band review (no appeal); proposal only if new taxpayer within 6 months"],
        ["Base-case indicative 1991 value", f"{gbp(BASE)} (range {gbp(LOW)} - {gbp(HIGH)}) - Band F"],
        ["Annual saving if Band E", f"{gbp2(SAVE_NOW)} (2026/27); potential refund to owner c.{gbp(TOT_A)} if backdated to entry (part-estimated)"],
    ], widths=[5, 11.5], size=9.5)
    d.add_heading("Why the case is weak", 2)
    for t in ["No. 9 Riflemans Close - same Elan scheme, 121 m2, sold new £514,995 in Dec 2019 - is Band F. It is the best comparable and it supports the current band.",
              f"Recent detached houses of 100-150 m2 within c.1 mile are mostly F/G ({n_adv} examples) rather than D/E ({n_lnb}, including Nos 12 and 14).",
              f"The VOA's own F/G split in the scheme implies an E/F boundary of c.{gbp(SR['implied_EF_threshold_jun2020'])} in 2020 new-build prices; the subject sold {SR['subject_margin_over_EF_threshold_pct']}% above it.",
              f"Indexing the 2020 price to April 1991 gives {gbp(UKB)}-{gbp(ENB)}; Band E needs both an unverified regional adjustment and a new-build deduction.",
              "No 1989-93 sales evidence is available from public sources."]:
        bl(d, t)
    d.add_heading("What helps the owner", 2)
    for t in ["Nos 12 and 14 Riflemans Close - larger (131 m2) detached bungalows, Band E (2026).",
              "A minority of modern / rebuilt detached houses of equal or larger size nearby are Band E (e.g. 94 Wingfield Avenue 123 m2; 22 Princess Road 142 m2; 81A Gravel Lane 146 m2; 36 Sunnybank Drive 148 m2, sold £901,000 in 2022).",
              f"The subject's price sits between median Band E ({gbp(RR['bandE_median_adj'])}) and Band F ({gbp(RR['bandF_median_adj'])}) resale values nearby."]:
        bl(d, t)
    d.add_heading("Next steps", 2)
    for t in ["Owner: provide the Elan floorplan (does the 120 m2 include the garage?); confirm bathrooms, plot, no alterations, and the date you became liable.",
              "Verify planning history/specification of the Band E houses relied on; watch for sales of Nos 12 and 14.",
              "Re-assess; if evidence firms up, submit the prepared band review (documents 05 and 06). Do not submit without owner approval."]:
        bl(d, t)
    out = os.path.join(P, "01_Executive_Summary.docx"); d.save(out); to_pdf(out); os.remove(out); print("exec done")

# ================================================================== BAND REVIEW
def build_review():
    d = new_doc("6 Riflemans Close - Council Tax band review request (DRAFT)")
    p(d, "OWNER'S NOTE - NOT FOR SUBMISSION", bold=True, size=13, color=(0xC0, 0x00, 0x00))
    for t in ["This is a draft for your review. Nothing has been submitted. Remove this page before sending.",
              "Our assessment of the case is WEAK. We recommend obtaining the further evidence listed in 10_Further_Information_Required.md before submitting.",
              "Before sending, confirm or correct every item in [square brackets], in particular: bathrooms, parking, plot, and that the house has not been altered or extended. Do not state that the 120 m2 includes the garage unless the Elan floorplan confirms it: the EPC methodology normally excludes an unheated integral garage, and a VOA caseworker may check.",
              "If you (or a tenant) became the Council Tax payer at 6 Riflemans Close within the last six months, you have a legal right to make a formal proposal (with appeal rights) instead - tell us and we will adapt the request.",
              "The letter acknowledges that No. 9 (same size) is Band F. Omitting it would not help: the VOA will consider it in any event.",
              "Relying on Nos 12/14 Riflemans Close and 36 Sunnybank Drive may prompt the VOA to review those properties' bands.",
              "Submit via the GOV.UK 'Challenge your Council Tax band' online service (text in 06_Online_Challenge_Submission.txt) or email ctinbox@hmrc.gov.uk. You must keep paying Council Tax while the review is considered (up to 12 months for a band review)."]:
        bl(d, t)
    d.add_page_break()
    p(d, "[Owner name]\n6 Riflemans Close\nWilmslow\nCheshire SK9 6DU\n[Email / telephone]\n\n[Date]", size=10)
    p(d, "Valuation Office Agency - Council Tax\nBy GOV.UK 'Challenge your Council Tax band' service / email: ctinbox@hmrc.gov.uk", size=10)
    p(d, "Request for a review of Council Tax band: 6 Riflemans Close, Wilmslow, Cheshire SK9 6DU\nBilling authority: Cheshire East Council - Local authority reference 20115916500609", bold=True)
    paras = [
        "I am the owner and Council Tax payer of the above dwelling. It is shown in the valuation list in Band F with effect from 11 January 2020. I ask the Listing Officer to review the band and to alter the list to Band E under regulation 3(1)(b) of the Council Tax (Alteration of Lists and Appeals) (England) Regulations 2009, on the basis that Band E should have been determined when the dwelling was first entered. I understand I do not currently have a right to make a formal proposal.",
        "1. Basis of valuation. The band depends on the amount the dwelling might reasonably have been expected to realise on the open market on 1 April 1991 on the assumptions in regulation 6 of the Council Tax (Situation and Valuation of Dwellings) Regulations 1992. Band E applies where that value is over £88,000 and does not exceed £120,000.",
        "2. The dwelling. A detached house built by Elan Homes and completed in 2019-20, with an EPC total floor area of 120 m2 (1,292 sq ft) (EPC 2068-7098-7307-6390-8234). It has four bedrooms [X bathrooms] and an integral garage [parking: ...; plot: ...]. It has not been extended or altered since completion [owner to confirm]. It is the smallest of the Elan detached houses on Riflemans Close.",
        "3. Lower-band comparables. The following detached dwellings, in the same street and the same South Wilmslow residential area, are in Band E although they are of similar or greater size:",
    ]
    for t in paras: p(d, t)
    table(d, ["#", "Address", "Band", "Type", "EPC floor area", "Distance", "Notes"],
          [[t["rank"], t["address"], t["band"], t["epc_type"], f'{int(t["epc_area_m2"])} m2 ({t["area_diff_pct"]:+.0f}%)', "same street" if t["dist_m"] == 0 else f'{t["dist_m"]} m',
            ("Also No. 14 (identical, Band E). " if t["rank"] == 1 else "") + (f'Band effective {t["band_effective"]}' if t.get("band_effective") else "")] for t in top5],
          widths=[0.6, 4.4, 1.2, 2.4, 2.4, 1.6, 4], size=8.5, band_col=2)
    paras2 = [
        "4. Larger and more valuable dwellings in Band E. In addition, several detached houses near the subject that are larger, and in some cases recorded at higher prices, are in Band E: 36 Sunnybank Drive (148 m2, Band E from 2022; sold for £901,000 in June 2022), 22 Princess Road (142 m2, Band E from 2018), 81A Gravel Lane (146 m2, Band E from 2016), 18 Beech Grove (125 m2, Band E from 2020; sold £650,000 in February 2022) and 94 Wingfield Avenue (123 m2, Band E from 2022). Nos 25 and 27 Sunnybank Drive, of 123 m2, are in Band F although smaller and recorded at lower prices than No. 36. This indicates that modern detached houses of the subject's size in South Wilmslow are not consistently placed in Band F.",
        "5. Same-street consistency. Nos 12 and 14 Riflemans Close are detached dwellings of 131 m2 - about 9% larger than the subject - entered in the list at Band E in 2026. I appreciate they are bungalows; however, they share the subject's location, are newer, and are larger.",
        f"6. Relative market position. HM Land Registry records show the dwelling was bought new for £505,495 in June 2020, a price that included a new-build premium. It was also supported by developer incentives: the headline price of £514,995 was reduced to £505,495, and Elan Homes contributed [up to £15,274] towards Stamp Duty Land Tax and [up to £10,000] towards my deposit [owner to confirm amounts actually paid], so the net price was about £480,221. Detached houses in Band E in the surrounding area resold between 2018 and 2023 at a median price, adjusted to June 2020 using the UK House Price Index, of about {gbp(RR['bandE_median_adj'])}, and {len(RR['bandE_at_or_above_subject'])} Band E houses sold for the same as or more than the subject on that basis. I recognise these are not 1989-93 sales and offer them only to show relative position.",
        "7. No. 9 Riflemans Close. I note that No. 9, of similar size, is also in Band F. In my view both are placed above the level indicated by the comparables above.",
        "8. Historical sales. As the dwelling was built in 2019-20 there are no 1989-93 sales of it. I have been unable to obtain 1989-93 sales of comparable houses from public sources and would be grateful if the VOA would identify any it relies upon.",
        "9. Requests. Please: (a) alter the band to Band E; (b) confirm the date from which any alteration takes effect - I understand that a correction of the band determined when the dwelling was entered would take effect from 11 January 2020 (regulation 11(9)); (c) if you decide not to alter the band, give written reasons, identifying the comparable dwellings and any sales evidence relied upon; and (d) provide, so far as it can lawfully be disclosed, the property-specific valuation information and comparables used to determine Band F for this dwelling.",
        "This request is based solely on the valuation of the dwelling at 1 April 1991; it is not based on affordability or the level of Council Tax charges.",
        "Yours faithfully,\n\n\n[Owner name]",
    ]
    for t in paras2: p(d, t)
    out = os.path.join(P, "05_Council_Tax_Band_Review.docx"); d.save(out); print("review done")

def build_online():
    t5 = "\n".join(f'{t["rank"]}. {t["address"]} - Band {t["band"]}, {t["epc_type"].lower()}, {int(t["epc_area_m2"])} m2 EPC' + (" (No. 14 identical, also Band E)" if t["rank"] == 1 else "") for t in top5)
    txt = f"""DRAFT - FOR OWNER REVIEW. DO NOT SUBMIT WITHOUT APPROVAL. Assessment: WEAK - further evidence recommended first.
Replace every [bracketed] item before use.

GOV.UK 'Challenge your Council Tax band' - band review (no legal right to make a proposal)

Property: 6 Riflemans Close, Wilmslow, Cheshire SK9 6DU
Local authority: Cheshire East Council - reference 20115916500609
Current band: F (effective 11 January 2020)   Band requested: E
I am the: [owner and Council Tax payer]

Reason for challenge (summary):
The band should reflect the value at 1 April 1991. 6 Riflemans Close is a detached house built in 2019-20 (Elan Homes), EPC floor area 120 m2 (1,292 sq ft), four bedrooms, integral garage, unaltered since built. Similar or larger detached homes in the same street and nearby are in Band E:

{t5}

Also in Band E although larger: 36 Sunnybank Drive SK9 6DY (148 m2, sold £901,000 Jun 2022 - its 123 m2 neighbours Nos 25/27 are Band F); 22 Princess Road SK9 6LD (142 m2); 81A Gravel Lane SK9 6LS (146 m2).

No. 9 Riflemans Close (similar size) is also Band F; I consider both above the level shown by these comparables. The house was bought new for £505,495 (Jun 2020, incl. new-build premium; headline £514,995 and, net of developer SDLT and deposit contributions, c.£480,221); Band E detached houses nearby resold 2018-23 at a median of about {gbp(RR['bandE_median_adj'])} (June 2020 terms).

No 1989-93 sales of comparable homes are publicly available - please identify any relied on. If the band is not changed, please give written reasons and the comparables used. Please confirm the effective date of any change (I understand 11 January 2020 under reg 11(9) of SI 2009/2270).

This challenge is based only on the 1991 valuation, not on affordability.
"""
    open(os.path.join(P, "06_Online_Challenge_Submission.txt"), "w").write(txt); print("online done", len(txt))

def build_log_md():
    with open(os.path.join(P, "09_Research_Log.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["#", "date_accessed", "category", "source", "search_terms_or_query", "url", "outcome", "data_retrieved", "limitations"])
        for i, r in enumerate(LOG, 1): w.writerow([i, ACCESSED] + list(r))
    md = ["# Further information required - 6 Riflemans Close, Wilmslow SK9 6DU", "", f"Prepared {TODAY}. Overall assessment: **WEAK**. These items determine whether a band review is worth submitting.", ""]
    md += ["## From the owner (priority)", "",
           "1. Received Dec 2026: 4 bedrooms, integral garage. Still needed: bathrooms, reception rooms, driveway spaces, approximate plot size; and the Elan floorplan showing whether the 120 m2 EPC area includes the garage (SAP conventions normally exclude an unheated integral garage).",
           "2. Confirmation that the house is unaltered since completion (no extension, loft or garage conversion, conservatory).",
           "3. The date you became liable for Council Tax at the property, and whether anyone else (e.g. a tenant) is now the taxpayer. If the taxpayer changed within the last six months, a **formal proposal** (with appeal rights) is available.",
           "4. Received Dec 2026: reservation agreement and incentives form (house type Southwold, integral single garage, incentives). Still needed: the Southwold floor plan with room dimensions, and the completion statement showing the SDLT and deposit contributions actually paid.",
           "5. Your first Council Tax bill (shows the liability start date; relevant to any refund).", ""]
    md += ["## Evidence still to obtain", "", "| # | Item | Importance | How | From |", "|---|---|---|---|---|"]
    md += [f"| {i} | {g[0]} | {g[1]} | {g[2]} | {g[3]} |" for i, g in enumerate(GAPS, 1)]
    md += ["", "## Questions for the Valuation Office (can be included in the review)", "",
           "- Which comparables and sales evidence were used to band 6 Riflemans Close (and No. 9) at Band F?",
           "- Were Nos 12 and 14 Riflemans Close banded by reference to the Elan houses, and why is a 131 m2 detached bungalow in Band E while a 120 m2 detached house is in Band F?",
           "- Confirmation of the effective date of any alteration (reg 11(9) SI 2009/2270).", "",
           "## Archive research (1989-93 sales)", "",
           "- Wilmslow Express / Wilmslow World and Manchester Evening News property pages, April 1989 - March 1993 (British Newspaper Archive; Wilmslow Library).",
           "- Cheshire Archives and Local Studies (Chester): estate agents' records, auction catalogues.",
           "- Local agents active in 1991 (e.g. firms then trading in Wilmslow) may hold sales registers.",
           "- Search terms: detached house, 4 bedroom, Wilmslow, Moor Lane, Lindow, price ranges £75,000-£160,000; dates in the form '1991', 'April 1991', 'spring 1991'.", "",
           "## Decision rule", "",
           "Submit the band review only if, after the above, at least three genuinely comparable **modern detached houses of 115-150 m2** within about half a mile are confirmed in Band E, or Nos 12/14 sell at a price at or above the subject's indexed value. Otherwise do not submit."]
    open(os.path.join(P, "10_Further_Information_Required.md"), "w").write("\n".join(md)); print("log + md done")

if __name__ == "__main__":
    build_report(); build_exec(); build_review(); build_online(); build_log_md()
