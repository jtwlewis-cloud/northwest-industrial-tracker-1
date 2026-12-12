"""Build 07_Comparable_Property_Map.pdf (+ PNG for the report). Schematic: postcode centroids
(postcodes.io) projected to metres around the subject; no basemap tiles (not available in the
research environment). Dwellings sharing a postcode are fanned out deterministically around
the centroid so counts are visible; positions within a postcode are therefore indicative."""
import os, math, json, zlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.backends.backend_pdf import PdfPages
from common import *

res, sc, top5 = load()
LAT0, LON0 = 53.319017, -2.256292
def xy(lat, lon): return ((lon - LON0) * math.cos(math.radians(LAT0)) * 111320, (lat - LAT0) * 110540)
COL = {"C": "#9ecae1", "D": "#4292c6", "E": "#2ca02c", "F": "#ff9f1c", "G": "#d62728", "H": "#7b3294"}
top_addr = {t["address"]: t["rank"] for t in top5}

def fan(df):
    pts = []
    for pc, g in df.groupby("postcode"):
        n = len(g); x0, y0 = xy(g.iloc[0]["lat"], g.iloc[0]["lon"])
        for k, (_, r) in enumerate(g.iterrows()):
            ang = 2 * math.pi * k / max(n, 1); rad = 0 if n == 1 else 14 + 3 * (k % 3)
            pts.append((x0 + rad * math.cos(ang), y0 + rad * math.sin(ang), r))
    return pts

def draw(ax, extent, df, label_top=True, title=""):
    for rr in (400, 800, 1200, 1600):
        if rr <= extent * 1.45:
            ax.add_patch(plt.Circle((0, 0), rr, fill=False, ls="--", lw=0.7, color="#7f7f7f"))
            ax.text(rr * 0.707, rr * 0.707, f"{rr} m ({rr/1609.34:.2f} mi)", fontsize=6, color="#595959")
    for x, y, r in fan(df):
        if abs(x) > extent or abs(y) > extent: continue
        b = r["band"]; is_new = r["s_age"] == 20
        ax.scatter(x, y, s=26 if is_new else 12, c=COL.get(b, "#bdbdbd"), marker="s" if is_new else "o",
                   edgecolors="black" if is_new else "none", linewidths=0.5, zorder=3, alpha=0.9)
        if label_top and r["address"] in top_addr:
            ax.scatter(x, y, s=150, facecolors="none", edgecolors="#2ca02c", linewidths=1.6, zorder=4)
            ax.annotate(f'C{top_addr[r["address"]]}', (x, y), xytext=(6, 6), textcoords="offset points", fontsize=8, weight="bold", color="#1b5e20")
    ax.scatter(0, 0, s=260, marker="*", c="black", zorder=5)
    ax.annotate("SUBJECT\n6 Riflemans Close (Band F)", (0, 0), xytext=(10, -26), textcoords="offset points", fontsize=7.5, weight="bold")
    ax.set_xlim(-extent, extent); ax.set_ylim(-extent, extent); ax.set_aspect("equal")
    ax.set_xlabel("metres east of subject"); ax.set_ylabel("metres north of subject"); ax.set_title(title, fontsize=10)
    ax.grid(alpha=0.15)

handles = [Line2D([], [], marker="*", ls="", color="black", ms=12, label="Subject (Band F)")]
for b in "DEFG": handles.append(Line2D([], [], marker="o", ls="", color=COL[b], ms=6, label=f"Band {b} detached (pre-2015)"))
handles.append(Line2D([], [], marker="s", ls="", color="white", markeredgecolor="black", ms=7, label="Square = built 2015+ (fill = band)"))
handles.append(Line2D([], [], marker="o", ls="", markerfacecolor="none", markeredgecolor="#2ca02c", ms=11, mew=1.6, label="Five strongest lower-band comparables (C1-C5)"))
handles.append(Line2D([], [], ls="--", color="#7f7f7f", label="Search radius rings"))

note = ("Schematic map. Points are HM Land Registry / ONS postcode centroids (postcodes.io) for detached dwellings with an EPC, coloured by VOA Council Tax band; "
        "dwellings sharing a postcode are fanned around the centroid. No 1989-93 historical transaction locations could be plotted because no verified 1989-93 transactions were obtained. "
        "Search extent: all postcodes with centroid within 1.7 km (c.1.06 miles) of SK9 6DU. Sources: VOA, EPC register, HMLR PPD, retrieved " + ACCESSED + ".")
out_pdf = os.path.join(P, "07_Comparable_Property_Map.pdf")
with PdfPages(out_pdf) as pdf:
    for ext, ttl in ((1750, "Detached dwellings within c.1.7 km of 6 Riflemans Close, by Council Tax band"),
                     (650, "Inner area (c.650 m) - Riflemans Close, Moor Lane, Burford Crescent, Lyndhurst Close, Arlington Crescent")):
        fig, ax = plt.subplots(figsize=(11.69, 8.27))
        draw(ax, ext, sc, title=ttl)
        ax.legend(handles=handles, loc="upper left", fontsize=7, framealpha=0.9)
        import textwrap
        fig.text(0.02, 0.008, "\n".join(textwrap.wrap(note, 230)), fontsize=6.5, va="bottom")
        fig.tight_layout(rect=(0, 0.06, 1, 1))
        pdf.savefig(fig)
        if ext == 1750: fig.savefig(os.path.join(AN, "map_wide.png"), dpi=170)
        else: fig.savefig(os.path.join(AN, "map_inner.png"), dpi=170)
        plt.close(fig)

# chart: floor area vs band for detached houses (helps the report)
fig, ax = plt.subplots(figsize=(9, 5))
for b in "DEFG":
    d = sc[(sc["band"] == b) & (sc["epc_type"] == "Detached house")]
    old = d[d["s_age"] != 20]; new = d[d["s_age"] == 20]
    ax.scatter(old["epc_area_m2"], [ "DEFG".index(b) + (zlib.crc32(a.encode()) % 100 - 50) / 250 for a in old["address"]], s=10, c=COL[b], alpha=0.5)
    ax.scatter(new["epc_area_m2"], ["DEFG".index(b)] * len(new), s=60, c=COL[b], marker="s", edgecolors="black", label=None)
ax.scatter([120], ["DEFG".index("F")], s=300, marker="*", c="black", zorder=5)
ax.annotate("Subject 120 m2", (120, 2), xytext=(8, 10), textcoords="offset points", fontsize=8)
ax.axvspan(110, 130, color="#dddddd", alpha=0.5, zorder=0)
ax.set_yticks(range(4)); ax.set_yticklabels([f"Band {b}" for b in "DEFG"]); ax.set_xlim(60, 260)
ax.set_xlabel("EPC total floor area (m2)"); ax.set_title("Detached houses within c.1.7 km: floor area vs band (squares = built 2015+)", fontsize=10)
ax.grid(alpha=0.2); fig.tight_layout(); fig.savefig(os.path.join(AN, "area_vs_band.png"), dpi=170); plt.close(fig)
print("saved", out_pdf)
