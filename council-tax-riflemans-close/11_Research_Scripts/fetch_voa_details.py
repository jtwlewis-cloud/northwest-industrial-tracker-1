"""Fetch VOA property-detail pages (effective date, improvement indicator, court code)
for a list of VOA detail URLs, with JSON caching.
Usage: python fetch_voa_details.py CACHE_DIR url1 url2 ...   (or pipe URLs on stdin)"""
import sys, os, re, json, html, time, hashlib, requests
UA = {"User-Agent": "Mozilla/5.0 (research script)"}
def detail(url):
    t = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", requests.get(url, headers=UA).text, flags=re.S))).split())
    g = lambda p: (re.search(p, t).group(1).strip() if re.search(p, t) else "")
    return {"url": url, "voa_ref": g(r"Local authority reference number\s+(\d+)"), "band": g(r"Council Tax band\s+([A-H])\b"),
            "improvement_indicator": g(r"Improvement indicator\s+(Yes|No)"), "band_effective": g(r"With effect from\s+(\d+ \w+ \d{4})"),
            "court_code": g(r"Court code\s+(\w+)")}
def get(cache, url):
    os.makedirs(cache, exist_ok=True)
    f = os.path.join(cache, "voad_" + hashlib.md5(url.encode()).hexdigest()[:16] + ".json")
    if os.path.exists(f):
        d = json.load(open(f))
        if d.get("band"): return d          # retry entries cached after a transient failure
    for attempt in range(3):
        d = detail(url); time.sleep(0.4)
        if d.get("band"): break
        time.sleep(3 * (attempt + 1))
    json.dump(d, open(f, "w")); return d
if __name__ == "__main__":
    cache = sys.argv[1]; urls = sys.argv[2:] or [l.strip() for l in sys.stdin if l.strip()]
    for u in urls: print(json.dumps(get(cache, u)))
