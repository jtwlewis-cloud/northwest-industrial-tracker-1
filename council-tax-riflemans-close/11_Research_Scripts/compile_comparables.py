"""Merge the area-survey cache (VOA bands, EPC details, HMLR price paid) into one
comparables table. Usage: python compile_comparables.py SURVEY_DIR OUT_CSV"""
import sys, os, json, re, csv, glob
D, OUT = sys.argv[1], sys.argv[2]
pcs = json.load(open(os.path.join(D, "postcodes.json")))

def norm(a):
    a = a.upper().replace(",", " ").split(); out = []
    for w in a:
        out.append(w)
        if w[0].isdigit(): break
        if len(out) >= 3: break
    return " ".join(out)

def street_of(addr):
    parts = [p.strip() for p in addr.split(",")]
    first = parts[0]
    m = re.match(r"^(?:FLAT\s+\S+\s+)?(?:[\dA-Z/-]*\d[\dA-Z/-]*\s+)?(.*)$", first.upper())
    return (m.group(1) if m and m.group(1) else (parts[1] if len(parts) > 1 else first)).title()

def load(n):
    f = os.path.join(D, n)
    return json.load(open(f)) if os.path.exists(f) else None

rows = []
for pc, meta in pcs.items():
    k = pc.replace(" ", "")
    voa = load(f"voa_{k}.json"); epcs = load(f"epc_{k}.json") or []; ppd = load(f"ppd_{k}.json") or []
    if voa is None: continue
    emap = {}
    for e in epcs:
        cid = e["url"].rsplit("/", 1)[-1]; det = load(f"epcd_{cid}.json")
        if det and norm(e["address"]) not in emap: emap[norm(e["address"])] = dict(det, url=e["url"], rating=e.get("rating", ""))
    pmap = {}
    for p in ppd:
        key = norm(((p.get("saon") + " ") if p.get("saon") else "") + p.get("paon", ""))
        pmap.setdefault(key, []).append(p)
    seen_urls = set()
    for r in voa:
        if len(r) < 2 or r[-1] in seen_urls: continue
        seen_urls.add(r[-1])
        addr, band = r[0], r[1]; nk = norm(addr); e = emap.get(nk, {}); sales = sorted(pmap.get(nk, []), key=lambda x: x["deed_date"])
        area = float(e["area"]) if e.get("area") else None
        rows.append({"address": addr, "postcode": pc, "street": street_of(addr), "dist_m": meta["dist_m"], "lat": meta["lat"], "lon": meta["lon"],
                     "band": band, "voa_url": r[-1] if r[-1].startswith("http") else "",
                     "epc_type": e.get("type", ""), "epc_area_m2": area, "epc_date": e.get("date", ""), "epc_url": e.get("url", ""),
                     "n_sales": len(sales),
                     "first_sale_date": sales[0]["deed_date"] if sales else "", "first_sale_price": sales[0]["price_paid"] if sales else "",
                     "first_sale_new_build": sales[0]["new_build"] if sales else "", "first_sale_type": sales[0]["property_type"] if sales else "",
                     "last_sale_date": sales[-1]["deed_date"] if sales else "", "last_sale_price": sales[-1]["price_paid"] if sales else "",
                     "last_sale_category": sales[-1]["transaction_category"] if sales else "",
                     "all_sales": "; ".join(f'{s["deed_date"]} £{int(s["price_paid"]):,} {s["property_type"]}{"/new" if s["new_build"]=="Y" else ""}/{s["transaction_category"]}' for s in sales)})
rows.sort(key=lambda r: (r["dist_m"], r["address"]))
w = csv.DictWriter(open(OUT, "w", newline=""), fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(len(rows), "dwellings compiled from", sum(1 for _ in glob.glob(os.path.join(D, "voa_*.json"))), "postcodes")
