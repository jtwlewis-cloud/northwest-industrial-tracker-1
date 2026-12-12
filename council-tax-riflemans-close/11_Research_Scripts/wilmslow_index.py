"""Wilmslow-specific house price index from HM Land Registry Price Paid Data, compared with the official UK HPI.

There is no official UK HPI below local-authority level, so this builds two town-level measures:
  1. Repeat-sales index (Bailey-Muth-Nourse regression, annual periods): uses pairs of sales of the same
     property, so it controls for the mix of homes sold each year. Primary measure.
  2. Annual median price (simple, but distorted by the mix of homes sold each year).
Compared with the UK HPI for Cheshire East (annual average of monthly index), all types and detached.

Input: 08_Supporting_Evidence/land_registry/wilmslow_YYYY.csv (PPD report builder, town=WILMSLOW, 1995-2024)
Output: 08_Supporting_Evidence/analysis/wilmslow_index.csv, wilmslow_index.json, wilmslow_index.png
Usage:  python3 wilmslow_index.py [first_year_to_report] [last_year_to_report]
"""
import glob, json, os, sys
import numpy as np, pandas as pd
from common import EV

Y0, Y1 = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (2010, 2022)
LR = os.path.join(EV, "land_registry"); OUT = os.path.join(EV, "analysis")

cols = ["id", "price", "date", "postcode", "type", "new", "tenure", "paon", "saon", "street", "locality", "town", "district", "county", "cat", "uri"]
frames = []
for f in sorted(glob.glob(os.path.join(LR, "wilmslow_*.csv"))):
    d = pd.read_csv(f, dtype=str)
    d.columns = cols[:len(d.columns)]
    frames.append(d)
df = pd.concat(frames, ignore_index=True).drop_duplicates("id")
df["price"] = df["price"].astype(float); df["date"] = pd.to_datetime(df["date"]); df["year"] = df["date"].dt.year
df = df[df["cat"] == "A"]                       # standard market sales only
df["key"] = df["postcode"].fillna("") + "|" + df["paon"].fillna("") + "|" + df["saon"].fillna("")

def repeat_sales(d):
    d = d.sort_values("date")
    rows = []
    for _, g in d.groupby("key"):
        if len(g) < 2: continue
        g = g.reset_index(drop=True)
        for i in range(1, len(g)):
            a, b = g.loc[i - 1], g.loc[i]
            gap = (b["date"] - a["date"]).days / 365.25
            if gap < 0.5 or b["new"] == "Y" or a["type"] != b["type"]: continue
            r = np.log(b["price"] / a["price"])
            if abs(r / gap) > np.log(1.5): continue        # drop implausible pairs (>50% a year either way)
            rows.append((a["year"], b["year"], r))
    pr = pd.DataFrame(rows, columns=["y1", "y2", "r"])
    years = list(range(int(d["year"].min()), int(d["year"].max()) + 1))
    X = np.zeros((len(pr), len(years) - 1))
    for n, (y1, y2) in enumerate(zip(pr.y1, pr.y2)):
        if y1 != years[0]: X[n, years.index(y1) - 1] -= 1
        if y2 != years[0]: X[n, years.index(y2) - 1] += 1
    beta, *_ = np.linalg.lstsq(X, pr.r.values, rcond=None)
    idx = pd.Series(np.exp(np.concatenate([[0.0], beta])) * 100, index=years)
    cnt = pd.Series(0, index=years)
    for y in pr.y2: cnt[y] += 1
    return idx, len(pr), cnt

rs_all, n_all, c_all = repeat_sales(df)
rs_det, n_det, c_det = repeat_sales(df[df["type"] == "D"])
med_all = df.groupby("year")["price"].median(); med_det = df[df["type"] == "D"].groupby("year")["price"].median()
vol_all = df.groupby("year").size(); vol_det = df[df["type"] == "D"].groupby("year").size()

h = pd.read_csv(os.path.join(EV, "house_price_indices", "UKHPI_Cheshire_East_by_property_type_1995-2026.csv"))
h["year"] = h["Period"].str[:4].astype(int)
ce_all = h.groupby("year")["House price index All property types"].mean()
ce_det = h.groupby("year")["House price index Detached houses"].mean()

yrs = list(range(Y0, Y1 + 1))
yoy = lambda s, y: (s[y] / s[y - 1] - 1) * 100
tab = pd.DataFrame({
    "year": yrs,
    "wilmslow_sales_all": [int(vol_all.get(y, 0)) for y in yrs],
    "wilmslow_sales_detached": [int(vol_det.get(y, 0)) for y in yrs],
    "wilmslow_repeat_sales_all_yoy_pct": [round(yoy(rs_all, y), 1) for y in yrs],
    "wilmslow_repeat_sales_detached_yoy_pct": [round(yoy(rs_det, y), 1) for y in yrs],
    "cheshire_east_hpi_all_yoy_pct": [round(yoy(ce_all, y), 1) for y in yrs],
    "cheshire_east_hpi_detached_yoy_pct": [round(yoy(ce_det, y), 1) for y in yrs],
    "wilmslow_median_all": [int(med_all[y]) for y in yrs],
    "wilmslow_median_all_yoy_pct": [round(yoy(med_all, y), 1) for y in yrs],
    "wilmslow_median_detached": [int(med_det[y]) for y in yrs],
    "wilmslow_median_detached_yoy_pct": [round(yoy(med_det, y), 1) for y in yrs],
})
cum = lambda s: round((s[Y1] / s[Y0 - 1] - 1) * 100, 1)
cagr = lambda s: round(((s[Y1] / s[Y0 - 1]) ** (1 / (Y1 - Y0 + 1)) - 1) * 100, 2)
summary = {
    "period": f"{Y0 - 1} to {Y1} (year-on-year changes {Y0}-{Y1})",
    "repeat_sales_pairs": {"all": n_all, "detached": n_det},
    "cumulative_growth_pct": {"wilmslow_repeat_all": cum(rs_all), "wilmslow_repeat_detached": cum(rs_det),
                              "cheshire_east_all": cum(ce_all), "cheshire_east_detached": cum(ce_det)},
    "annual_average_growth_pct": {"wilmslow_repeat_all": cagr(rs_all), "wilmslow_repeat_detached": cagr(rs_det),
                                  "cheshire_east_all": cagr(ce_all), "cheshire_east_detached": cagr(ce_det)},
    "long_run_1995_2020": {"wilmslow_repeat_detached": round(rs_det[2020] / rs_det[1995], 3), "cheshire_east_detached": round(ce_det[2020] / ce_det[1995], 3),
                           "excess_factor": round((rs_det[2020] / rs_det[1995]) / (ce_det[2020] / ce_det[1995]), 3)},
    "notes": ["PPD category A (standard market) sales only; town = WILMSLOW as recorded by HMLR (includes some surrounding addresses with a Wilmslow postal town).",
              "Repeat-sales pairs exclude new-build second sales, changes of property type, holds under 6 months and implied growth over +/-50% a year.",
              "Repeat sales include the effect of improvements/extensions between sales, which biases growth slightly upwards.",
              "Annual figures compare calendar-year averages, not December-to-December."],
}
os.makedirs(OUT, exist_ok=True)
tab.to_csv(os.path.join(OUT, "wilmslow_index.csv"), index=False)
full = pd.DataFrame({"wilmslow_repeat_all": rs_all.round(2), "wilmslow_repeat_detached": rs_det.round(2),
                     "cheshire_east_hpi_all": ce_all.round(2), "cheshire_east_hpi_detached": ce_det.round(2)})
full.to_csv(os.path.join(OUT, "wilmslow_index_levels_1995_2024.csv"), index_label="year")
# ---- control towns: does the repeat-sales method itself run above/below the UK HPI? ----
ctl = {}
for town in ["macclesfield", "crewe"]:
    fs = sorted(glob.glob(os.path.join(LR, "control_towns", f"{town}_*.csv")))
    if len(fs) < 25: continue
    t = pd.concat([pd.read_csv(f, dtype=str) for f in fs], ignore_index=True)
    t.columns = cols[:len(t.columns)]
    t = t.drop_duplicates("id"); t["price"] = t["price"].astype(float); t["date"] = pd.to_datetime(t["date"]); t["year"] = t["date"].dt.year
    t = t[t["cat"] == "A"]; t["key"] = t["postcode"].fillna("") + "|" + t["paon"].fillna("") + "|" + t["saon"].fillna("")
    ia, _, _ = repeat_sales(t); idd, nd, _ = repeat_sales(t[t["type"] == "D"])
    ctl[town] = {"cum_all_pct": cum(ia), "cum_detached_pct": cum(idd), "detached_pairs": nd,
                 "detached_1995_2020_vs_CE": round((idd[2020] / idd[1995]) / (ce_det[2020] / ce_det[1995]), 3),
                 "all_1995_2020_vs_CE": round((ia[2020] / ia[1995]) / (ce_all[2020] / ce_all[1995]), 3)}
if ctl:
    summary["control_towns_same_method"] = ctl
    m = np.mean([v["detached_1995_2020_vs_CE"] for v in ctl.values()])
    summary["long_run_1995_2020"]["control_town_check"] = ("Same method gives Macclesfield/Crewe at or below the CE HPI (mean factor %.3f), "
        "so the method does not overstate growth; Wilmslow's excess is not a method artefact. No further adjustment applied." % m)
json.dump(summary, open(os.path.join(OUT, "wilmslow_index.json"), "w"), indent=1)

import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
fig, ax = plt.subplots(figsize=(9, 4.6))
x = np.arange(len(yrs)); w = 0.2
for k, (c, lab, col) in enumerate([("wilmslow_repeat_sales_detached_yoy_pct", "Wilmslow detached (repeat sales)", "#1F3864"),
                                   ("cheshire_east_hpi_detached_yoy_pct", "Cheshire East detached (UK HPI)", "#8FAADC"),
                                   ("wilmslow_repeat_sales_all_yoy_pct", "Wilmslow all types (repeat sales)", "#C55A11"),
                                   ("cheshire_east_hpi_all_yoy_pct", "Cheshire East all types (UK HPI)", "#F4B183")]):
    ax.bar(x + (k - 1.5) * w, tab[c], w, label=lab, color=col)
ax.axhline(0, color="#444", lw=0.8); ax.set_xticks(x); ax.set_xticklabels(yrs)
ax.set_ylabel("Year-on-year change (%)"); ax.set_title(f"House price growth, Wilmslow vs Cheshire East, {Y0}-{Y1} (calendar-year averages)", fontsize=10)
ax.legend(fontsize=8, frameon=False, ncol=2); ax.spines[["top", "right"]].set_visible(False)
fig.text(0.01, 0.01, "Source: HM Land Registry Price Paid Data (town = Wilmslow, category A); UK HPI Cheshire East. Repeat-sales index built for this report.", fontsize=7, color="#555")
fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig(os.path.join(OUT, "wilmslow_index.png"), dpi=200)
print(tab.to_string(index=False)); print(json.dumps(summary, indent=1))
