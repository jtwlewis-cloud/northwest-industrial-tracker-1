"""Shared data, constants and the research log used by the deliverable builders."""
import os, json, datetime
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.abspath(os.path.join(HERE, ".."))
EV = os.path.join(P, "08_Supporting_Evidence")
AN = os.path.join(EV, "analysis")
ACCESSED = "2026-12-12"

def load():
    res = json.load(open(os.path.join(AN, "analysis_results.json")))
    sc = pd.read_csv(os.path.join(AN, "comparables_scored.csv"))
    top5 = json.load(open(os.path.join(AN, "top5.json"))) if os.path.exists(os.path.join(AN, "top5.json")) else []
    return res, sc, top5

# ---------------------------------------------------------------- Council Tax (Wilmslow Town Council area totals)
# Verified from Cheshire East published charge schedules (08_Supporting_Evidence/council_tax_charges).
CT_VERIFIED = {
    "2024/25": {"D": 2182.91, "E": 2668.00, "F": 3153.09, "src": "Cheshire East 'Council Tax charges 2024-25' PDF, Wilmslow Town Council row"},
    "2025/26": {"D": 2310.00, "E": 2823.33, "F": 3336.66, "src": "Cheshire East 'Council Tax charges 2025-26' PDF, Wilmslow Town Council row"},
    "2026/27": {"D": 2428.53, "E": 2968.20, "F": 3507.88, "src": "Cheshire East 'Council Tax charges 2026-27' PDF, Wilmslow Town Council row"},
}
# Not verified: Band D back-cast from 2024/25 at 5.0% a year (Cheshire East has raised Band D by 2.99%-4.99% a year).
BACKCAST_RATE = 0.05
def ct_band_d_estimates():
    d = {}
    base = CT_VERIFIED["2024/25"]["D"]
    for i, y in enumerate(["2023/24", "2022/23", "2021/22", "2020/21", "2019/20"], start=1):
        d[y] = round(base / (1 + BACKCAST_RATE) ** i, 2)
    return d

# ---------------------------------------------------------------- research log
LOG = [
 # (category, source, search terms / query, url, outcome, data retrieved, limitations)
 ("Subject identification", "Web search", '"Riflemans Close" Wilmslow; "6 Riflemans Close" Wilmslow SK9', "https://www.rightmove.co.uk ; https://www.onthemarket.com ; https://area360.uk/postcode/SK96DU",
  "Successful", "Postcode SK9 6DU; cul-de-sac off Moor Lane, South Wilmslow; listings for other houses on the street", "No listing found for No. 6 itself"),
 ("Subject identification", "postcodes.io API", "SK9 6DU", "https://api.postcodes.io/postcodes/SK96DU",
  "Successful", "Centroid 53.319017,-2.256292; ward Wilmslow West and Chorley; parish Wilmslow; postcode introduced Jan 2020", "Centroid only - all 13 dwellings share one point"),
 ("Council Tax bands", "VOA 'Check your Council Tax band' (public search form)", "Postcode SK9 6DU", "https://www.tax.service.gov.uk/check-council-tax-band/search-council-tax-advanced",
  "Successful", "Bands for all 13 dwellings on Riflemans Close", "None"),
 ("Council Tax bands", "VOA property detail pages", "All 13 Riflemans Close addresses", "https://www.tax.service.gov.uk/check-council-tax-band/property/671d45e4-4182-b27d-1aa4-0194cc41117d (No. 6)",
  "Successful", "No. 6: Band F, effective 11 Jan 2020, improvement indicator No, ref 20115916500609; effective dates and indicators for all neighbours", "VOA does not publish the valuation or comparables behind a band"),
 ("EPC", "GOV.UK Find an energy certificate", "Postcode SK9 6DU (domestic)", "https://find-energy-certificate.service.gov.uk/find-a-certificate/search-by-postcode?postcode=SK9+6DU",
  "Successful", "13 EPCs; No. 6 detached house, 120 m2 total floor area, B (84), dated 26 Mar 2020", "EPC 'total floor area' is not a verified RICS GIA measurement"),
 ("Land Registry", "HMLR Price Paid Data (PPD report builder CSV)", "Postcode SK9 6DU, all records", "https://landregistry.data.gov.uk/app/ppd/ppd_data.csv?postcode=SK9+6DU",
  "Successful", "No. 6 sold new 26 Jun 2020 for £505,495 (detached, freehold, category A); all street transactions", "PPD starts Jan 1995; category B and 'O' records may not be open-market sales"),
 ("Developer / specification", "Rightmove listing pages (public)", "Listings 91634211, 171691379, 145832138, 173532470, 90011934", "https://www.rightmove.co.uk/properties/91634211",
  "Partly successful", "Elan Homes, built 2020 (agent statements); No. 8 c.150 m2 4-bed Band F; 5-bed 2,021 sq ft Band G; shared-ownership semis Band C", "Agents' particulars: unverified; asking prices only. Listing 145832138 removed (HTTP 410)"),
 ("Developer / planning", "Web search", 'Elan Homes "Moor Lane" Wilmslow "Ned Yates"; "Land at Riflemans Close"; "The Larches" / "Lindow Fields" Wilmslow',
  "https://elan-homes.co.uk/about-elan/news/ ; https://moderngov.cheshireeast.gov.uk/documents/s47808/16 1560M.pdf ; https://www.plota.co.uk/application/211370",
  "Partly successful", "Elan Homes schemes off Moor Lane (The Larches; Lindow Fields); application 16/1560M (Ned Yates Nurseries, 14 dwellings, Elan Homes); 21/1496M (2 detached bungalows, Yew Tree Farm, Moor Lane)",
  "Could not confirm which consent or brochure covers Riflemans Close; elan-homes.co.uk and moderngov hosts not reachable from this environment"),
 ("Planning history", "Cheshire East planning portal", "Applications 16/1560M, 17/2236M, address search", "https://planning.cheshireeast.gov.uk/applicationdetails.aspx?pr=16/1560M",
  "Unsuccessful", "Portal returned 'Planning system unavailable - urgent maintenance'", "Planning history of No. 6, house type plans and any extensions not verified"),
 ("Legislation", "legislation.gov.uk", "LGFA 1992 ss.5, 21; SI 1992/550 reg 6; SI 2009/2270 regs 3, 4, 11", "https://www.legislation.gov.uk/ukpga/1992/14/section/5",
  "Successful", "Statutory bands, valuation date, valuation assumptions, proposal windows, effective dates", "Reg 6 of SI 1992/550 served as 'made' version; later amendments (1994 Order) noted in VOA PN1"),
 ("Guidance", "GOV.UK content API", "challenge-council-tax-band; understand-how-council-tax-bands-are-assessed; council-tax-manual practice notes", "https://www.gov.uk/challenge-council-tax-band",
  "Successful", "Proposal vs band review rules; up to 5 lower-band comparables; sales 1 Apr 1989-31 Mar 1993; VOA does not use house price indices; 'tone of the list' (Domblides v LO 2008)", "None"),
 ("Tribunal decisions", "Valuation Tribunal Service website search", "Wilmslow", "https://www.valuationtribunal.gov.uk/?s=Wilmslow",
  "Unsuccessful", "No Wilmslow banding decisions returned by site search", "VTE decisions database not searchable from this environment"),
 ("Tribunal decisions", "Web search", "Valuation Tribunal Wilmslow council tax new build detached band", "https://caselaw.nationalarchives.gov.uk/ewhc/admin/2024/486",
  "Partly successful", "Clark v Bunyan (LO) [2024] EWHC 486 (Admin) - 2006 detached chalet bungalow, E to F; Domblides v LO [2008] EWHC 3271 (Admin)", "Judgments not read in full (host unreachable); cited for existence and subject matter only"),
 ("Historical transactions 1989-93", "Web search", 'Wilmslow house prices 1991 detached "£" Moor Lane / South Wilmslow 1990 1991 1992', "(general web)",
  "Unsuccessful", "None - results were current listings only", "No free archive of 1989-93 completed sales"),
 ("Historical transactions 1989-93", "British Newspaper Archive / Wilmslow Express / MEN archive", "Not attempted", "https://www.britishnewspaperarchive.co.uk",
  "Not accessible", "None", "Subscription service and host not reachable; requires manual archive research"),
 ("House price indices", "HMLR UK HPI (API + CSV download)", "Cheshire East by property type 1995-2026; England and UK 1989-1995", "https://landregistry.data.gov.uk/app/ukhpi",
  "Successful", "CE detached index Jan-95 21.9, Jun-20 80.2; England Apr-91 18.3, Jan-95 17.6; UK Apr-91 20.1, Jan-95 19.6", "No regional or local series before 1995; secondary cross-check only (VOA does not use indices)"),
 ("House price indices", "ONS 'House price data: quarterly tables'", "Regional simple averages", "https://www.ons.gov.uk/economy/inflationandpriceindices/datasets/housepriceindexmonthlyquarterlytables1to19",
  "Partly successful", "Table 15 only (from Q2 1992); ONS states simple averages are not comparable over time", "Not used in valuation"),
 ("House price indices", "Nationwide regional quarterly series", "North West Q2 1991 / Q1 1995", "https://www.nationwide.co.uk/house-price-index",
  "Not accessible", "Q2 2020 NW average £170,216 (search result only)", "Download host not reachable; NW 1991-95 bridge therefore treated as an unverified sensitivity"),
 ("House price indices", "Web search (UK Housing Review Table 47a)", "North West average house price 1990 1995", "https://www.ukhousingreview.org.uk/ukhr1011/updates/pdf/11-047ab.pdf",
  "Partly successful", "NW simple average £50,005 (1990) and £56,533 (1995) per search snippet", "Unverified snippet; not mix-adjusted; used only to frame the NW sensitivity"),
 ("Council Tax charges", "Cheshire East website", "council-tax-charges-YYYY-YY.pdf", "https://www.cheshireeast.gov.uk/pdf/council-tax/council-tax-charges-2026-27.pdf",
  "Partly successful", "Wilmslow totals verified for 2024/25, 2025/26, 2026/27", "2019/20-2023/24 schedules not found at predictable URLs; moderngov host unreachable; earlier years estimated"),
 ("Area survey", "VOA + EPC register + HMLR PPD (scripted)", "All postcodes with centroid within 1.7 km of SK9 6DU (327 postcodes)", "see 11_Research_Scripts/area_survey.py",
  "Successful", "Bands, EPC type/floor area (Band D-H addresses) and price paid records; compiled in area_comparables_compiled.csv", "EPC details fetched only for Band D-H addresses; EPC areas of older houses may include post-1993 extensions"),
 ("Area survey", "VOA property detail pages (scripted)", "Detached dwellings 90-155 m2 in the survey", "see 11_Research_Scripts/fetch_voa_details.py",
  "Successful", "Effective dates and improvement indicators for shortlisted comparables", "None"),
 ("Site access", "Network policy", "landregistry.data.gov.uk, EPC register, VOA, legislation, Cheshire East hosts", "n/a",
  "Resolved", "Hosts initially blocked; added to the environment allow-list with user approval", "moderngov.cheshireeast.gov.uk, elan-homes.co.uk, nationwide.co.uk, BNA not added"),
 ("Subject characteristics", "Owner (direct information, Dec 2026)", "Bedrooms; garage", "n/a",
  "Successful", "4 bedrooms; integral garage; owner states 120 m2 EPC area includes the garage", "Owner statement, not inspected. EPC area basis conflicts with SAP convention (unheated integral garages normally excluded) - floorplan needed"),
 ("Subject characteristics", "EPC register - assessor details, Nos 6, 8, 9", "Certificates 2068-7098-7307-6390-8234 etc.", "https://find-energy-certificate.service.gov.uk/energy-certificate/2068-7098-7307-6390-8234",
  "Successful", "All three on-construction SAP EPCs by the same Elmhurst-accredited practice (Nos 6 and 8 same assessor); floor-area basis consistent within the scheme", "Certificates do not state garage treatment explicitly"),
 ("Subject characteristics", "Owner-supplied Elan reservation agreement and confirmation of incentives (Dec 2019)", "Plot 9 Lindow Field", "owner document (redacted extract in 08_Supporting_Evidence/owner_documents)",
  "Successful", "House type Southwold, integral single garage; headline £514,995 reduced to £505,495; up to £15,274 SDLT + £10,000 deposit contributions; Help to Buy", "Maximum contributions - actual amounts paid unconfirmed; no floor area stated"),
 ("Subject characteristics", "Web search / Elan website for Southwold floor area", "Elan Homes Southwold sq ft", "https://www.elan-homes.co.uk/developments/hazelfields/southwold",
  "Failed", "None", "elan-homes.co.uk and onthemarket.com not reachable from research environment"),
 ("Subject characteristics", "Owner-supplied Elan Lindow Fields brochure (photos: cover, p.5, site plan, pp.16-17)", "Southwold; Brandon Special", "owner document",
  "Successful", "Southwold 4-bed, integral single garage 5.25x2.40 m, total 1,283 sq ft; Brandon Special 4-bed, detached garage, 1,298 sq ft; site plan: 14 homes incl. 4 affordable", "Brochure 'typical' plans; plot-specific variations possible"),
 ("Subject characteristics", "Owner-supplied completion statement (purchase)", "Plot 9 Lindow Fields", "owner document",
  "Successful", "Incentives from Sellers £25,274; SDLT £15,274; Help to Buy contribution £101,099; price £505,495", "Personal and bank details not reproduced"),
 ("Comparables", "Owner information - No. 9 Riflemans Close", "House type; extension", "n/a",
  "Successful", "No. 9 is a Brandon Special with a c.150 sq ft extension (consistent with VOA improvement indicator Yes)", "Owner statement; extension size not verified"),
 ("Indexation", "HMLR PPD repeat sales (survey cache, 327 postcodes)", "Detached, cat. A, first sale 1995-2000, second 2017-23", "11_Research_Scripts/repeat_sales.py",
  "Successful", "Local/CE-index growth: median 1.149 (n=92); 1.107 with VOA indicator No (n=15)", "Improvements between sales bias local growth upwards; small filtered sample"),
 ("Comparables", "HMLR PPD / VOA / EPC - Moorfield Drive SK9 6DL (owner suggestion)", "Moorfield Drive", "survey cache; area_comparables_compiled.csv",
  "Successful", "15 dwellings: 11 E, 3 F, 1 G. E with EPC: Nos 1 (125 m2), 3 (112), 9 (115), 10 (166). 1995 sales: No. 8 (E) £106,000; No. 11 (F) £116,500", "Post-1993 sales; most houses lack EPCs; build/extension history unverified"),
 ("Comparables", "Rightmove house-prices pages, Moorfield Drive (Zoopla not reachable from research environment)", "SK9 6DL", "https://www.rightmove.co.uk/house-prices/sk9-6dl.html",
  "Successful", "Archived listing details: Nos 1, 3, 12 four-bed detached with garages; No. 9 four-bed link-detached; No. 3 marketed 1,601 sq ft; No. 4 six-bed", "Agent marketing, not verified; sold prices are HMLR data already held"),
 ("Indexation", "HMLR PPD - all sales, town = WILMSLOW, 1995-2024 (and control towns Macclesfield, Crewe)", "town=WILMSLOW, MACCLESFIELD, CREWE; category A", "https://landregistry.data.gov.uk/app/ppd/ppd_data.csv?town=WILMSLOW",
  "Successful", "Wilmslow repeat-sales index: detached 1995-2020 x4.94 vs CE HPI x3.95 (1.25x); 2010-22 YoY table; controls at/below CE HPI", "Calendar-year averages; 1991-95 Wilmslow movement unknown; some improvement bias"),
 ("Comparables", "Owner report - 12 Riflemans Close sale", "No. 12 sale price", "n/a; HMLR re-checked 12 Dec 2026 (not yet registered)",
  "Owner-reported (unverified)", "No. 12 (131 m2 bungalow, Band E) sold for £750,000; date not stated", "Not verified; HMLR shows only the 2025 category B transfers (£482,500 and £610,000) - must be evidenced before use"),
 ("FOI / VOA data", "VOA FOI disclosure log (pre-2015, National Archives web archive)", "disclosureLog.html (user-supplied link)", "https://webarchive.nationalarchives.gov.uk/ukgwa/20141002132555/http://www.voa.gov.uk/corporate/About/Policy/disclosureLog.html",
  "Blocked", "None - archive serves a CAPTCHA to automated access (not circumvented)", "Owner can view it in a browser"),
 ("FOI / VOA data", "VOA FOI disclosure log 2015-2025 (GOV.UK collection, content API)", "All 73 entries; keywords 1991/sale/price/evidence/band", "https://www.gov.uk/government/collections/valuation-office-agency-freedom-of-information-disclosure-log",
  "Successful", "No entry disclosing 1991 sales or prices; only 6 of 73 entries still resolvable (2015-18 entries withdrawn)", "Older entries not retrievable"),
 ("FOI / VOA data", "ICO decision notices; VOA data catalogue (web search)", "VOA FOI 1991 sales council tax s.44", "https://ico.org.uk/action-weve-taken/decision-notices/2015/03/fs50563305/",
  "Successful", "ICO repeatedly upholds VOA refusals of banding/sales evidence under FOIA s.44(1)(a); VOA catalogue lists 1991-era domestic sales prices as held but unpublished", "Search summaries; decision notices not read in full"),
]

GAPS = [
 ("RESOLVED Dec 2026 - Southwold floor plan (brochure: 1,283 sq ft incl. garage)", "Done", "Elan Homes sales brochure; owner's purchase documents; Cheshire East planning file (approved house-type drawings)", "Owner; Elan Homes; Cheshire East (portal down at time of research)"),
 ("Bathrooms and plot size of No. 6 (4 bedrooms and integral garage confirmed by owner, Dec 2026)", "Medium", "Owner confirmation; title plan (HMLR, £7); purchase particulars", "Owner / HMLR"),
 ("RESOLVED Dec 2026 - EPC 120 m2 matches brochure gross area incl. garage", "Done", "Brochure", "Owner"),
 ("Verified GIA of No. 6 and comparables", "Medium", "On-site measurement to RICS Code of Measuring Practice; EPC area used as proxy", "Owner / surveyor"),
 ("RESOLVED Dec 2026 - no alterations to No. 6; garage unconverted (owner)", "Done", "Owner confirmation; Building Control records", "Owner / Cheshire East Building Control"),
 ("Developer and planning consent for Nos 12 and 14 (Band E bungalows)", "High", "Planning history (likely 21/1496M or successor); developer; sale prices once registered", "Cheshire East planning; HMLR PPD (updates monthly)"),
 ("Verify reported £750,000 sale of No. 12 (owner report, Dec 2026) and first market sale of No. 14", "High", "HMLR PPD once registered (not shown at 12 Dec 2026); selling agent confirmation", "HMLR / agent"),
 ("Completed sales 1 Apr 1989 - 31 Mar 1993 of comparable Wilmslow houses", "High", "Wilmslow Express / Manchester Evening News property pages (BNA); Cheshire Archives; local agents' records; VOA sales evidence", "Cheshire Archives & Local Studies; Wilmslow Library; VOA (on request)"),
 ("VOA valuation basis and comparables used for No. 6 (and No. 9)", "High", "Request to VOA (Council Tax: band review request / Subject Access-type request for property valuation information)", "VOA"),
 ("Wilmslow Band D totals 2019/20-2023/24", "Medium", "Cheshire East council tax setting reports (moderngov) or annual bills", "Cheshire East / owner's bills"),
 ("Who was liable 11 Jan - 25 Jun 2020", "Medium", "Owner's first bill; Cheshire East account history", "Owner / Cheshire East"),
 ("Improvement / extension status of established Band E houses relied upon", "Medium", "Planning histories; VOA improvement indicators (captured for shortlisted comps)", "Cheshire East planning; VOA"),
 ("North West house price movement April 1991 - January 1995", "Low", "Nationwide North West quarterly series; Halifax regional series", "Nationwide / Halifax (download not reachable here)"),
]
