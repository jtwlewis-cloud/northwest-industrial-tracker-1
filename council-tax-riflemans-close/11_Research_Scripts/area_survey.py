"""Area survey: for every postcode within RADIUS metres of the subject, collect
(1) VOA Council Tax bands, (2) EPC property type + floor area, (3) HMLR price-paid records.
Results cached as JSON so the script can be re-run/resumed.
Usage: python area_survey.py OUTDIR [radius_m=1700] [worker_index] [n_workers]"""
import sys, os, json, time, math, re, csv, io, html, requests
sys.path.insert(0, os.path.dirname(os.path.abspath(sys.argv[0])) if sys.argv and sys.argv[0] else ".")
from voa_band_lookup import search as voa_search
OUT = sys.argv[1] if len(sys.argv) > 1 else "survey"; RADIUS = int(sys.argv[2]) if len(sys.argv) > 2 else 1700
os.makedirs(OUT, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (research script)"}
SUBJ = (53.319017, -2.256292)  # SK9 6DU centroid (postcodes.io)

def hav(a, b):
    R = 6371000; p1, p2 = map(math.radians, (a[0], b[0])); dl = math.radians(b[1]-a[1]); dp = p2-p1
    return 2*R*math.asin(math.sqrt(math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2))

def cache(name, fn):
    f = os.path.join(OUT, name)
    if os.path.exists(f): return json.load(open(f))
    v = fn(); json.dump(v, open(f, "w")); return v

def postcodes():
    found = {}
    step = 0.006  # ~ 670m lat grid
    for dy in range(-3, 4):
        for dx in range(-5, 6):
            lat, lon = SUBJ[0] + dy*step, SUBJ[1] + dx*step*1.65
            if hav(SUBJ, (lat, lon)) > RADIUS + 700: continue
            r = requests.get("https://api.postcodes.io/postcodes", params={"lat": lat, "lon": lon, "radius": 1000, "limit": 100}).json()
            for p in (r.get("result") or []):
                d = hav(SUBJ, (p["latitude"], p["longitude"]))
                if d <= RADIUS: found[p["postcode"]] = {"lat": p["latitude"], "lon": p["longitude"], "dist_m": round(d)}
            time.sleep(0.2)
    return found

def epc(pc):
    t = requests.get("https://find-energy-certificate.service.gov.uk/find-a-certificate/search-by-postcode",
                     params={"postcode": pc, "property_type": "domestic"}, headers=UA).text
    out = []
    for row in re.findall(r'<tr class="govuk-table__row">(.*?)</tr>', t, re.S):
        link = re.search(r'href="(/energy-certificate/[^"]+)"', row)
        cells = [" ".join(html.unescape(re.sub(r"<[^>]+>", " ", c)).split()) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)]
        if link: out.append({"address": cells[0], "rating": cells[1] if len(cells) > 1 else "", "valid_until": cells[2] if len(cells) > 2 else "",
                             "url": "https://find-energy-certificate.service.gov.uk" + link.group(1)})
    return out

def epc_detail(url):
    t = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", requests.get(url, headers=UA).text, flags=re.S))).split())
    g = lambda p: (re.search(p, t).group(1).strip() if re.search(p, t) else "")
    return {"type": g(r"Property type\s+(.*?)\s+Total floor area"), "area": g(r"Total floor area\s+([\d.]+)\s*square metres"),
            "date": g(r"Date of certificate\s+(\d+ \w+ \d{4})")}

def norm(a):
    """First address token(s) before the street, upper-case, e.g. '6', 'FLAT 2', 'THE BEECHES'."""
    a = a.upper().replace(",", " ").split()
    out = []
    for w in a:
        out.append(w)
        if w[0].isdigit(): break
        if len(out) >= 3: break
    return " ".join(out)

def ppd(pc):
    r = requests.get("https://landregistry.data.gov.uk/app/ppd/ppd_data.csv", params={"postcode": pc, "header": "true", "limit": "all"}, headers=UA)
    return list(csv.DictReader(io.StringIO(r.text)))

if __name__ == "__main__":
    pcs = cache("postcodes.json", postcodes)
    print(len(pcs), "postcodes within", RADIUS, "m", file=sys.stderr)
    s = requests.Session()
    W = int(sys.argv[3]) if len(sys.argv) > 3 else 0; N = int(sys.argv[4]) if len(sys.argv) > 4 else 1  # worker W of N
    for i, (pc, meta) in enumerate(sorted(pcs.items(), key=lambda x: x[1]["dist_m"])):
        if i % N != W: continue
        key = pc.replace(" ", "")
        try:
            v = cache(f"voa_{key}.json", lambda: voa_search(pc, s)[0])
            e = cache(f"epc_{key}.json", lambda: epc(pc))
            cache(f"ppd_{key}.json", lambda: ppd(pc))
            # house number/name -> band, only fetch EPC detail for Band D-H addresses (relevant size band)
            want = {norm(r[0]) for r in v if len(r) > 1 and r[1] in ("D", "E", "F", "G", "H")}
            seen = set()
            for c in e:
                k = norm(c["address"])
                if k not in want or k in seen: continue
                seen.add(k)   # results list newest certificate first
                cid = c["url"].rsplit("/", 1)[-1]
                cache(f"epcd_{cid}.json", lambda: (time.sleep(0.15), epc_detail(c["url"]))[1])
        except Exception as ex:
            print("ERR", pc, ex, file=sys.stderr); time.sleep(5)
        if i % 10 == 0: print(i, pc, meta["dist_m"], file=sys.stderr)
