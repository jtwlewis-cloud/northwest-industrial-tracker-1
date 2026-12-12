"""Core analysis for the 6 Riflemans Close Council Tax band investigation.

Inputs (all retrieved 12 Dec 2026, archived in 08_Supporting_Evidence):
  - VOA band list + EPC data for SK9 6DU          (voa_records/Riflemans_Close_VOA_EPC_summary.csv)
  - HMLR Price Paid Data for SK9 6DU               (land_registry/HMLR_PPD_SK9_6DU_2026-12-12.csv)
  - Area survey (VOA/EPC/PPD, postcodes <=1.7 km)  (area_survey/area_comparables_compiled.csv)
  - UK HPI Cheshire East by property type          (house_price_indices/...)
  - UK HPI England & UK 1989-1995                  (house_price_indices/...)
Outputs: analysis_results.json and comparables_scored.csv in 08_Supporting_Evidence/analysis/.

Usage: python analysis.py PROJECT_DIR
"""
import sys, os, csv, json, math, re
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch_voa_details import get as voa_detail
VOAD_CACHE = os.environ.get("VOAD_CACHE", "/tmp/claude-0/s/786626976881/scratchpad/voad")

P = sys.argv[1] if len(sys.argv) > 1 else ".."
EV = os.path.join(P, "08_Supporting_Evidence")
OUT = os.path.join(EV, "analysis"); os.makedirs(OUT, exist_ok=True)

SUBJECT = {"address": "6 Riflemans Close, Wilmslow, Cheshire SK9 6DU", "postcode": "SK9 6DU", "band": "F",
           "band_effective": "11 January 2020", "improvement_indicator": "No",
           "voa_ref": "20115916500609", "epc_area_m2": 120.0, "epc_type": "Detached house",
           "epc_rating": "B (84)", "epc_date": "26 March 2020",
           "sale_price": 505495, "sale_date": "2020-06-26", "sale_new_build": True,
           "developer": "Elan Homes (per agents' particulars for neighbouring houses; not confirmed for No. 6 specifically)"}
M2_TO_SQFT = 10.7639
E_CEIL, F_CEIL = 120000, 160000

# ---------------------------------------------------------------- indices
hpi = pd.read_csv(os.path.join(EV, "house_price_indices", "UKHPI_Cheshire_East_by_property_type_1995-2026.csv"))
hpi["Period"] = hpi["Period"].astype(str)
DET = dict(zip(hpi["Period"], hpi["House price index Detached houses"]))
ALL = dict(zip(hpi["Period"], hpi["House price index All property types"]))
eng = pd.read_csv(os.path.join(EV, "house_price_indices", "UKHPI_England_1989-1995.csv"))
uk = pd.read_csv(os.path.join(EV, "house_price_indices", "UKHPI_UK_1989-1995.csv"))
ENG = dict(zip(eng["Period"].astype(str), eng["House price index All property types"]))
UKI = dict(zip(uk["Period"].astype(str), uk["House price index All property types"]))

def fmt_addr(a):
    a = a.title()
    return re.sub(r"\b([A-Z][a-z]?\d[\dA-Za-z]?) (\d[A-Za-z]{2})\b", lambda m: (m.group(1) + " " + m.group(2)).upper(), a)

def det_idx(date):
    ym = str(date)[:7]
    if ym in DET: return DET[ym]
    last = max(k for k in DET if k <= ym); return DET[last]

BRIDGES = {  # factor converting a Jan-1995 value to an Apr-1991 value
    "England (UK HPI, Apr-91 18.3 / Jan-95 17.6)": ENG["1991-04"] / ENG["1995-01"],
    "United Kingdom (UK HPI, Apr-91 20.1 / Jan-95 19.6)": UKI["1991-04"] / UKI["1995-01"],
    "North West sensitivity (assumed 0.93 - unverified, see notes)": 0.93,
}
CE_DET_1995 = DET["1995-01"]

def to_1991(price, date, bridge):
    return price * (CE_DET_1995 / det_idx(date)) * bridge

def adj_to(price, date, target="2020-06"):
    return price * det_idx(target) / det_idx(date)

res = {"subject": SUBJECT, "indices": {"ce_detached_1995_01": CE_DET_1995, "ce_detached_2020_06": DET["2020-06"],
       "ce_detached_latest": [max(DET), DET[max(DET)]], "england_1991_04": ENG["1991-04"], "england_1995_01": ENG["1995-01"],
       "uk_1991_04": UKI["1991-04"], "uk_1995_01": UKI["1995-01"], "bridges": BRIDGES}}

# ---------------------------------------------------------------- 1. direct indexation of subject sale
grid = []
for bname, b in BRIDGES.items():
    for nbp in (0.0, 0.10, 0.15):
        v = to_1991(SUBJECT["sale_price"] * (1 - nbp), SUBJECT["sale_date"], b)
        grid.append({"bridge": bname, "bridge_factor": round(b, 5), "new_build_premium_removed": nbp,
                     "factor_total": round((1 - nbp) * CE_DET_1995 / det_idx(SUBJECT["sale_date"]) * b, 5),
                     "indicative_1991_value": round(v), "band": "E" if v <= E_CEIL else ("F" if v <= F_CEIL else "G")})
res["indexation_grid"] = grid
res["break_even_2020_price_for_band_E"] = {bn: round(E_CEIL / (CE_DET_1995 / det_idx(SUBJECT["sale_date"]) * b)) for bn, b in BRIDGES.items()}

# ---------------------------------------------------------------- 2. street + scheme relativity
street = pd.read_csv(os.path.join(EV, "voa_records", "Riflemans_Close_VOA_EPC_summary.csv"))
ppd = pd.read_csv(os.path.join(EV, "land_registry", "HMLR_PPD_SK9_6DU_2026-12-12.csv"))
ppd["no"] = ppd["paon"].astype(str)
srows = []
for _, r in street.iterrows():
    no = r["address"].split()[0]
    sales = ppd[ppd["no"] == no].sort_values("deed_date")
    first = sales.iloc[0] if len(sales) else None
    area = float(r["epc_floor_area_m2"]) if not pd.isna(r["epc_floor_area_m2"]) else None
    d = {"no": no, "address": fmt_addr(r["address"]), "band": r["band"], "band_effective": r["band_effective"],
         "improvement_indicator": r["improvement_indicator"], "epc_type": r["epc_property_type"], "epc_area_m2": area,
         "epc_area_sqft": round(area * M2_TO_SQFT) if area else None, "epc_date": r["epc_date"], "epc_url": r.get("epc_url", ""),
         "voa_url": r["voa_url"],
         "sales": [{"date": s["deed_date"], "price": int(s["price_paid"]), "type": s["property_type"], "new": s["new_build"],
                    "cat": s["transaction_category"]} for _, s in sales.iterrows()]}
    if first is not None:
        d["first_price"], d["first_date"], d["first_new"], d["first_cat"] = int(first["price_paid"]), first["deed_date"], first["new_build"], first["transaction_category"]
        d["first_price_adj_jun2020"] = round(adj_to(d["first_price"], d["first_date"]))
        d["first_price_psf"] = round(d["first_price"] / d["epc_area_sqft"], 0) if area else None
        d["first_price_adj_psf"] = round(d["first_price_adj_jun2020"] / d["epc_area_sqft"], 0) if area else None
        d["indicative_1991_uk_bridge"] = round(to_1991(d["first_price"], d["first_date"], BRIDGES["United Kingdom (UK HPI, Apr-91 20.1 / Jan-95 19.6)"]))
    srows.append(d)
res["street"] = srows

# market-sale new-build houses on the Elan scheme (category A, new build)
mk = [s for s in srows if s.get("first_new") == "Y" and s.get("first_cat") == "A" and s["epc_type"] == "Detached house"]
f_max = max((s["first_price_adj_jun2020"] for s in mk if s["band"] == "F"), default=None)
g_min = min((s["first_price_adj_jun2020"] for s in mk if s["band"] == "G"), default=None)
res["scheme_relativity"] = {
    "note": "Elan new-build detached houses, first (new-build, category A) sales, indexed to June 2020 on UK HPI Cheshire East detached.",
    "highest_F_adj": f_max, "lowest_G_adj": g_min,
    "implied_FG_boundary_jun2020": round((f_max + g_min) / 2) if f_max and g_min else None,
}
if f_max and g_min:
    lo, hi = min(f_max, g_min), max(f_max, g_min)
    ratio_mid = F_CEIL / ((f_max + g_min) / 2)
    res["scheme_relativity"].update({
        "boundary_range": [lo, hi],
        "implied_ratio_1991_per_2020": round(ratio_mid, 5),
        "implied_ratio_range": [round(F_CEIL / hi, 5), round(F_CEIL / lo, 5)],
        "implied_EF_threshold_jun2020": round(E_CEIL / ratio_mid),
        "implied_EF_threshold_range": [round(E_CEIL / (F_CEIL / lo)), round(E_CEIL / (F_CEIL / hi))],
        "subject_implied_1991": round(SUBJECT["sale_price"] * adj_to(1, SUBJECT["sale_date"]) * ratio_mid),
        "subject_margin_over_EF_threshold_pct": round((SUBJECT["sale_price"] / (E_CEIL / ratio_mid) - 1) * 100, 1),
        "overlap_note": "Where highest F price exceeds lowest G price, size/spec (not price alone) drove the VOA's split; the boundary is a range not a point."})

# 1991 £/m2 bracketing from banded floor areas within the scheme (houses only)
f_houses = [s for s in srows if s["epc_type"] == "Detached house" and s["band"] == "F" and s["epc_area_m2"]]
g_houses = [s for s in srows if s["epc_type"] == "Detached house" and s["band"] == "G" and s["epc_area_m2"]]
largest_F = max(f_houses, key=lambda s: s["epc_area_m2"]); smallest_G = min(g_houses, key=lambda s: s["epc_area_m2"])
res["rate_bracket"] = {
    "largest_F_house": [largest_F["no"], largest_F["epc_area_m2"]], "smallest_G_house": [smallest_G["no"], smallest_G["epc_area_m2"]],
    "max_rate_per_m2_implied_by_F": round(F_CEIL / largest_F["epc_area_m2"]), "min_rate_per_m2_implied_by_G": round(F_CEIL / smallest_G["epc_area_m2"]),
    "subject_value_at_min_rate": round(SUBJECT["epc_area_m2"] * F_CEIL / smallest_G["epc_area_m2"]),
    "subject_value_at_max_rate": round(SUBJECT["epc_area_m2"] * F_CEIL / largest_F["epc_area_m2"]),
    "caveat": "Assumes value is proportional to floor area. In practice smaller houses command a higher rate per m2, so the true subject value sits towards (or above) the upper figure."}

# ---------------------------------------------------------------- 3. area comparables + band-blind scoring
comp_f = os.path.join(EV, "area_survey", "area_comparables_compiled.csv")
comps = pd.read_csv(comp_f) if os.path.exists(comp_f) else pd.DataFrame()
scored = []
if len(comps):
    comps = comps[~comps["band"].isin(["Deleted"])].copy()
    comps["epc_type"] = comps["epc_type"].fillna("")
    for _, r in comps.iterrows():
        typ = r["epc_type"]; area = r["epc_area_m2"] if not pd.isna(r["epc_area_m2"]) else None
        if "Detached" not in typ or "Semi" in typ: continue
        if area is None: continue
        if r["address"].upper().startswith("6 RIFLEMANS CLOSE"): continue
        # --- band-blind score (0-100). Band is never an input.
        s_type = 25 if typ == "Detached house" else (15 if typ == "Detached bungalow" else 10)
        dpct = (area - SUBJECT["epc_area_m2"]) / SUBJECT["epc_area_m2"] * 100
        s_size = max(0.0, 25 * (1 - abs(dpct) / 25))
        fs_new = str(r.get("first_sale_new_build", "")) == "Y"; fs_date = str(r.get("first_sale_date", ""))
        built = int(fs_date[:4]) if fs_new and fs_date[:4].isdigit() else None
        epc_yr = None
        if built is None and str(r.get("epc_date", "")).strip():
            pass
        vd = {}
        if 90 <= area <= 155 and str(r.get("voa_url", "")).startswith("http"):
            vd = voa_detail(VOAD_CACHE, r["voa_url"])
        eff = vd.get("band_effective", ""); eff_yr = int(eff[-4:]) if eff[-4:].isdigit() else None
        if built is None and eff_yr and eff_yr >= 1994 and vd.get("improvement_indicator") == "No":
            built = eff_yr; era_src = "VOA list entry date"
        else:
            era_src = "HMLR new-build sale"
        if built and built >= 2015: s_age = 20; era = f"built c.{built} ({era_src})"
        elif built and built >= 1994: s_age = 12; era = f"built c.{built} ({era_src})"
        else: s_age = 6; era = "pre-1994 / unknown"
        same_street = str(r["street"]).upper() == "RIFLEMANS CLOSE"
        dist = int(r["dist_m"])
        s_prox = 15 if same_street else (12 if dist <= 400 else 8 if dist <= 800 else 5 if dist <= 1200 else 2)
        has_sale = not pd.isna(r.get("first_sale_price")) and str(r.get("first_sale_price")) != ""
        s_evid = 10 if has_sale else 6
        s_dev = 5 if same_street and typ == "Detached house" else 0
        score = round(min(100, s_type + s_size + s_age + s_prox + s_evid + s_dev), 1)
        last_p = r.get("last_sale_price"); last_d = r.get("last_sale_date")
        adj = None
        if has_sale and isinstance(last_d, str) and last_d >= "1995-01":
            adj = round(adj_to(float(last_p), last_d))
        scored.append({"address": fmt_addr(r["address"]), "postcode": r["postcode"], "street": r["street"], "dist_m": dist,
                       "lat": r["lat"], "lon": r["lon"], "band": r["band"], "epc_type": typ, "epc_area_m2": area,
                       "epc_area_sqft": round(area * M2_TO_SQFT), "area_diff_pct": round(dpct, 1), "era": era,
                       "first_sale_date": fs_date if fs_date != "nan" else "", "first_sale_price": r.get("first_sale_price"),
                       "last_sale_date": last_d if isinstance(last_d, str) else "", "last_sale_price": last_p,
                       "last_sale_category": r.get("last_sale_category"), "last_sale_adj_jun2020": adj,
                       "all_sales": r.get("all_sales", ""), "voa_url": r.get("voa_url", ""), "epc_url": r.get("epc_url", ""),
                       "epc_date": r.get("epc_date", ""),
                       "band_effective": eff, "improvement_indicator": vd.get("improvement_indicator", ""), "court_code": vd.get("court_code", ""),
                       "s_type": s_type, "s_size": round(s_size, 1), "s_age": s_age, "s_prox": s_prox, "s_evid": s_evid, "s_dev": s_dev,
                       "score": score})
    sc = pd.DataFrame(scored).sort_values(["score", "dist_m"], ascending=[False, True])
    sc.to_csv(os.path.join(OUT, "comparables_scored.csv"), index=False)
    # summaries
    near = sc[(sc["epc_area_m2"].between(100, 145))]
    res["area_summary"] = {
        "dwellings_compiled": int(len(comps)), "detached_with_epc": int(len(sc)),
        "band_counts_detached_100_145m2": near["band"].value_counts().to_dict(),
        "band_counts_detached_100_145m2_newbuild2015plus": near[near["s_age"] == 20]["band"].value_counts().to_dict(),
        "band_by_size_newbuild": sc[sc["s_age"] == 20][["address", "band", "epc_area_m2", "first_sale_price", "first_sale_date"]].sort_values("epc_area_m2").to_dict("records"),
    }
    # resale relativity: band E detached houses, last sale 2018-2023, adjusted to June 2020
    rr = sc[(sc["band"].isin(["D", "E"])) & sc["last_sale_adj_jun2020"].notna() & (sc["last_sale_date"] >= "2018-01") & (sc["last_sale_date"] <= "2023-12")]
    rf = sc[(sc["band"].isin(["F"])) & sc["last_sale_adj_jun2020"].notna() & (sc["last_sale_date"] >= "2018-01") & (sc["last_sale_date"] <= "2023-12")]
    res["resale_relativity"] = {
        "subject_price_jun2020": SUBJECT["sale_price"],
        "bandE_count": int(len(rr)), "bandE_median_adj": float(rr["last_sale_adj_jun2020"].median()) if len(rr) else None,
        "bandE_max_adj": float(rr["last_sale_adj_jun2020"].max()) if len(rr) else None,
        "bandE_at_or_above_subject": rr[rr["last_sale_adj_jun2020"] >= SUBJECT["sale_price"]][["address", "band", "epc_type", "epc_area_m2", "last_sale_date", "last_sale_price", "last_sale_adj_jun2020"]].to_dict("records"),
        "bandF_count": int(len(rf)), "bandF_median_adj": float(rf["last_sale_adj_jun2020"].median()) if len(rf) else None,
    }

json.dump(res, open(os.path.join(OUT, "analysis_results.json"), "w"), indent=1, default=str)
print(json.dumps({k: res[k] for k in ("indexation_grid", "break_even_2020_price_for_band_E", "scheme_relativity", "rate_bracket")}, indent=1, default=str))
if "area_summary" in res:
    print(json.dumps({k: res["area_summary"][k] for k in ("dwellings_compiled", "detached_with_epc", "band_counts_detached_100_145m2", "band_counts_detached_100_145m2_newbuild2015plus")}, indent=1))
    print(json.dumps(res["resale_relativity"], indent=1, default=str)[:3000])
