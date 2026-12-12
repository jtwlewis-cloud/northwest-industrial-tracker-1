"""Download HM Land Registry Price Paid Data by postal town, one CSV per calendar year.
Usage: python3 fetch_town_ppd.py TOWN OUTDIR [first_year] [last_year]
e.g.   python3 fetch_town_ppd.py WILMSLOW ../08_Supporting_Evidence/land_registry 1995 2024
       python3 fetch_town_ppd.py CREWE ../08_Supporting_Evidence/land_registry/control_towns
"""
import os, sys, requests
town, out = sys.argv[1].upper(), sys.argv[2]
y0, y1 = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (1995, 2024)
os.makedirs(out, exist_ok=True)
for y in range(y0, y1 + 1):
    f = os.path.join(out, f"{town.lower()}_{y}.csv")
    if os.path.exists(f) and os.path.getsize(f) > 0: continue
    r = requests.get("https://landregistry.data.gov.uk/app/ppd/ppd_data.csv",
                     params={"header": "true", "limit": "all", "town": town, "min_date": f"1-1-{y}", "max_date": f"31-12-{y}"},
                     headers={"User-Agent": "research-script"}, timeout=300)
    r.raise_for_status(); open(f, "wb").write(r.content); print(town, y, r.content.count(b"\n"))
