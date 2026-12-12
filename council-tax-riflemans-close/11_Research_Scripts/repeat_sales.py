"""Repeat-sales test: did detached houses in the survey area (c.1 mile of the subject, South Wilmslow)
grow faster than the Cheshire East detached UK HPI between the late 1990s and c.2020?

If they did, indexing the subject's 2020 price back with the authority-wide index overstates its 1991 value.

Method: HMLR PPD (cached per postcode by area_survey.py). Pairs of category-A, non-new-build sales of the same
detached property (paon+saon+postcode), first sale 1995-2000, second sale 2017-2023. For each pair:
    local growth = price2/price1 ; index growth = CE detached HPI(month2)/HPI(month1) ; excess = local/index.
Optionally restricted to dwellings whose VOA improvement indicator is 'No' (reduces, but does not remove,
the upward bias from extensions/improvements between sales).

Usage: python3 repeat_sales.py SURVEY_CACHE_DIR
"""
import csv, glob, json, os, statistics as st, sys
from common import P, EV

cache = sys.argv[1] if len(sys.argv) > 1 else "/tmp/claude-0/s/786626976881/scratchpad/survey"
hpi = {}
with open(os.path.join(EV, "house_price_indices", "UKHPI_Cheshire_East_by_property_type_1995-2026.csv")) as f:
    for r in csv.DictReader(f):
        if r["House price index Detached houses"]:
            hpi[r["Period"]] = float(r["House price index Detached houses"])

# improvement indicator by normalised address from the scored comparables
def key(paon, saon, pc): return (str(paon).strip().upper(), str(saon).strip().upper(), pc.replace(" ", "").upper())
impr = {}
with open(os.path.join(EV, "analysis", "comparables_scored.csv")) as f:
    for r in csv.DictReader(f):
        first = r["address"].split(",")[0].strip()
        num = first.split(" ")[0]
        impr[(num.upper(), r["postcode"].replace(" ", "").upper())] = (r["improvement_indicator"], r["band"], r["epc_area_m2"])

sales = {}
for fn in glob.glob(os.path.join(cache, "ppd_*.json")):
    for s in json.load(open(fn)):
        if s.get("property_type") != "D" or s.get("transaction_category") != "A" or s.get("new_build") == "Y":
            continue
        sales.setdefault(key(s["paon"], s["saon"], s["postcode"]), []).append((s["deed_date"], float(s["price_paid"]), s))

pairs = []
for k, v in sales.items():
    v.sort(key=lambda x: (x[0], x[1]))
    early = [x for x in v if "1995-01" <= x[0][:7] <= "2000-12"]
    late = [x for x in v if "2017-01" <= x[0][:7] <= "2023-12"]
    if not early or not late:
        continue
    a, b = early[-1], late[0]
    ia, ib = hpi.get(a[0][:7]), hpi.get(b[0][:7])
    if not ia or not ib:
        continue
    local, idx = b[1] / a[1], ib / ia
    ii = impr.get((k[0], k[2]), ("unknown", "", ""))
    addr = f'{a[2]["saon"] + " " if a[2]["saon"] else ""}{a[2]["paon"]} {a[2]["street"].title()}, {a[2]["postcode"]}'
    pairs.append({"address": addr, "sale1": a[0], "price1": a[1], "sale2": b[0], "price2": b[1],
                  "local_growth": round(local, 3), "index_growth": round(idx, 3), "excess": round(local / idx, 3),
                  "improvement_indicator": ii[0], "band": ii[1], "epc_m2": ii[2]})

def summ(rows):
    if not rows: return {"n": 0}
    ex = sorted(r["excess"] for r in rows)
    q = st.quantiles(ex, n=4) if len(ex) >= 4 else [ex[0], st.median(ex), ex[-1]]
    return {"n": len(ex), "median_excess": round(st.median(ex), 3), "lower_quartile": round(q[0], 3), "upper_quartile": round(q[2], 3),
            "geo_mean_excess": round(st.geometric_mean(ex), 3)}

out = {"all_pairs": summ(pairs),
       "improvement_indicator_No": summ([r for r in pairs if r["improvement_indicator"] == "No"]),
       "improvement_indicator_Yes": summ([r for r in pairs if r["improvement_indicator"] == "Yes"]),
       "bands_E_F_only": summ([r for r in pairs if r["band"] in ("E", "F")]),
       "bands_E_F_indicator_No": summ([r for r in pairs if r["band"] in ("E", "F") and r["improvement_indicator"] == "No"])}
os.makedirs(os.path.join(EV, "analysis"), exist_ok=True)
with open(os.path.join(EV, "analysis", "repeat_sales_pairs.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(pairs[0].keys())); w.writeheader(); w.writerows(sorted(pairs, key=lambda r: r["excess"]))
json.dump(out, open(os.path.join(EV, "analysis", "repeat_sales_summary.json"), "w"), indent=1)
print(json.dumps(out, indent=1))
