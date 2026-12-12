"""Select the five strongest lower-band comparables (by band-blind score) and the strongest
adverse (higher-band, recent new-build) evidence; write top5.json and update analysis_results.json."""
import os, json
import pandas as pd
from common import *

res = json.load(open(os.path.join(AN, "analysis_results.json")))
sc = pd.read_csv(os.path.join(AN, "comparables_scored.csv"))
SUBJ = 120.0

def why(r):
    w = []
    if "Riflemans Close" in r["address"]: w.append("same street as the subject")
    elif r["dist_m"] <= 400: w.append(f"{int(r['dist_m'])} m from the subject in the same South Wilmslow residential area")
    else: w.append(f"{int(r['dist_m'])} m from the subject")
    w.append(r["epc_type"].lower())
    d = r["area_diff_pct"]
    w.append(f"EPC floor area {r['epc_area_m2']:.0f} m2 ({'+' if d >= 0 else ''}{d:.0f}% vs subject)")
    if r["s_age"] == 20: w.append(f"modern build ({r['era']})")
    t = "; ".join(w); return t[0].upper() + t[1:] + "."

def weak(r):
    w = []
    if r["epc_type"] != "Detached house": w.append("different property type (bungalow) - GOV.UK guidance asks for the same type")
    if r["s_age"] < 20: w.append("older construction: likely different age, style and specification; EPC area may include post-1993 extensions not reflected in its band")
    if isinstance(r.get("improvement_indicator"), str) and r["improvement_indicator"] == "Yes": w.append("VOA improvement indicator 'Yes' (band may rise on next sale)")
    if "Riflemans Close" in r["address"] and r["epc_type"] != "Detached house": w.append("not part of the Elan scheme; entered the list in 2026 and its band has not been tested")
    if r["epc_area_m2"] < SUBJ: w.append("smaller than the subject")
    if pd.isna(r["last_sale_price"]): w.append("no recorded sale since 1995")
    if "VOA list entry" in str(r["era"]): w.append("build history inferred from the VOA list-entry date (not verified): may be a replacement dwelling or a re-entry after alterations")
    if not w: return "None material identified."
    t = "; ".join(w); return t[0].upper() + t[1:] + "."

from fetch_voa_details import get as voa_detail
VOAD_CACHE = os.environ.get("VOAD_CACHE", "/tmp/claude-0/s/786626976881/scratchpad/voad")
def conflict(r):  # HMLR records the dwelling as semi/terraced/flat although the EPC says detached
    s = r["all_sales"] if isinstance(r["all_sales"], str) else ""
    return any(f" {t}/" in s for t in ("S", "T", "F")) and "Detached" in r["epc_type"]
# Selection rule: (1) best same-street lower-band dwelling (GOV.UK: same street/estate first);
# (2) remaining places by band-blind score among Band E (proposed band) dwellings, excluding
#     records with HMLR/EPC type conflicts and improvement indicator 'Yes'.
low = sc[sc["band"].isin(["E"])].copy()
low = low[~low.apply(conflict, axis=1)]
low = low[low["improvement_indicator"].fillna("") != "Yes"]
same = low[low["address"].str.contains("Riflemans Close")].sort_values(["score", "address"], ascending=[False, True]).head(1)
rest = low[~low["address"].isin(same["address"])].sort_values(["score", "dist_m"], ascending=[False, True])
picked = pd.concat([same, rest]).head(5)
for i in picked.index:
    if pd.isna(sc.at[i, "improvement_indicator"]) and str(sc.at[i, "voa_url"]).startswith("http"):
        d = voa_detail(VOAD_CACHE, sc.at[i, "voa_url"]); picked.at[i, "improvement_indicator"] = d["improvement_indicator"]; picked.at[i, "band_effective"] = d["band_effective"]
top = []
for k, (_, r) in enumerate(picked.iterrows(), start=1):
    d = {c: (None if pd.isna(r[c]) else r[c]) for c in ["address", "postcode", "band", "epc_type", "epc_area_m2", "area_diff_pct", "era", "dist_m", "last_sale_date",
                                                        "last_sale_price", "last_sale_adj_jun2020", "band_effective", "improvement_indicator", "score", "voa_url", "epc_url", "all_sales", "lat", "lon"]}
    d["rank"] = k; d["why"] = why(r); d["weak"] = weak(r)
    if "12 Riflemans Close" in r["address"]: d["why"] += " No. 14 Riflemans Close is an identical 131 m2 detached bungalow, also Band E (effective 7 Oct 2026)."
    for c in ("dist_m",): d[c] = int(d[c])
    top.append(d)
json.dump(top, open(os.path.join(AN, "top5.json"), "w"), indent=1, default=str)

adv = sc[(sc["band"].isin(["F", "G"])) & (sc["s_age"] == 20) & (sc["epc_area_m2"].between(100, 150)) & (~sc["address"].str.contains("Riflemans Close"))].sort_values("dist_m")
res["adverse_newbuild"] = [{c: (None if pd.isna(r[c]) else r[c]) for c in ["address", "band", "epc_type", "epc_area_m2", "era", "dist_m", "first_sale_date", "first_sale_price", "band_effective"]} for _, r in adv.iterrows()]
newlow = sc[(sc["band"].isin(["D", "E"])) & (sc["s_age"] == 20) & (sc["epc_area_m2"].between(100, 150))].sort_values("dist_m")
res["lowband_newbuild"] = [{c: (None if pd.isna(r[c]) else r[c]) for c in ["address", "band", "epc_type", "epc_area_m2", "era", "dist_m", "first_sale_date", "first_sale_price", "band_effective"]} for _, r in newlow.iterrows()]
big = sc[(sc["band"].isin(["D", "E"])) & (sc["epc_area_m2"] >= 120) & ((sc["s_age"] == 20) | ((sc["last_sale_adj_jun2020"].fillna(0) >= 505495) & (sc["last_sale_date"].fillna("") >= "2018-01") & (sc["last_sale_category"].fillna("") == "A")))]
big = big[~big.apply(conflict, axis=1)].sort_values("dist_m")
res["larger_or_more_valuable_in_lower_band"] = [{c: (None if pd.isna(r[c]) else r[c]) for c in ["address", "band", "epc_type", "epc_area_m2", "era", "dist_m", "last_sale_date", "last_sale_price", "last_sale_category", "last_sale_adj_jun2020", "band_effective", "improvement_indicator"]} for _, r in big.iterrows()]
json.dump(res, open(os.path.join(AN, "analysis_results.json"), "w"), indent=1, default=str)
for t in top: print(t["rank"], t["address"], t["band"], t["epc_type"], t["epc_area_m2"], t["era"], t["dist_m"], t["score"], t["improvement_indicator"])
print("adverse new-build F/G 100-150 m2:", len(res["adverse_newbuild"]))
for a in res["adverse_newbuild"]: print("  ", a)
print("larger/more valuable lower-band:", len(res["larger_or_more_valuable_in_lower_band"]))
for a in res["larger_or_more_valuable_in_lower_band"][:25]: print("  L", a["address"], a["band"], a["epc_area_m2"], a["era"], a["dist_m"], a["last_sale_date"], a["last_sale_price"], a["last_sale_adj_jun2020"], a["improvement_indicator"])
print("low-band new-build D/E 100-150 m2:", len(res["lowband_newbuild"]))
for a in res["lowband_newbuild"]: print("  ", a)
