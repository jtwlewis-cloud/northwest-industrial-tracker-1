"""Fetch EPC certificates (by postcode search on the public GOV.UK register) and VOA
property-detail pages for every address in a VOA CSV produced by voa_band_lookup.py.
Usage: python epc_and_voa_details.py voa.csv "SK9 6DU" out.csv"""
import sys, re, html, csv, time, requests
UA = {"User-Agent": "Mozilla/5.0 (research script)"}
def clean(s): return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())
EPC = "https://find-energy-certificate.service.gov.uk"

def epc_list(pc):
    t = requests.get(f"{EPC}/find-a-certificate/search-by-postcode", params={"postcode": pc, "property_type": "domestic"}, headers=UA).text
    out = {}
    for row in re.findall(r'<tr class="govuk-table__row">(.*?)</tr>', t, re.S):
        link = re.search(r'href="(/energy-certificate/[^"]+)"', row)
        cells = [clean(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)]
        if link:
            num = re.match(r"(?:Flat\s+)?([\dA-Za-z]+)", cells[0].replace(",", "")).group(1)
            out.setdefault(num, []).append((cells[0], EPC + link.group(1)))
    return out

def epc_detail(url):
    t = clean(requests.get(url, headers=UA).text)
    def g(p):
        m = re.search(p, t); return m.group(1).strip() if m else ""
    return {"epc_url": url,
            "epc_property_type": g(r"Property type\s+(.*?)\s+Total floor area"),
            "epc_floor_area_m2": g(r"Total floor area\s+([\d.]+)\s*square metres"),
            "epc_date": g(r"Date of certificate\s+(\d+ \w+ \d{4})"),
            "epc_rating": g(r"energy rating is\s+([A-G])"),
            "epc_text_sample": t[t.find("Property type"):t.find("Property type")+200]}

def voa_detail(url):
    t = clean(requests.get(url, headers=UA).text)
    def g(p):
        m = re.search(p, t); return m.group(1).strip() if m else ""
    return {"voa_ref": g(r"Local authority reference number\s+(\d+)"),
            "improvement_indicator": g(r"Improvement indicator\s+(Yes|No)"),
            "band_effective": g(r"With effect from\s+(\d+ \w+ \d{4})"),
            "court_code": g(r"Court code\s+(\w+)")}

if __name__ == "__main__":
    voa = list(csv.DictReader(open(sys.argv[1])))
    epcs = epc_list(sys.argv[2])
    res = []
    for r in voa:
        num = re.match(r"(?:FLAT\s+)?([\dA-Z]+)", r["address"]).group(1)
        row = {"address": r["address"], "band": r["band"], "voa_url": r["detail_url"]}
        row.update(voa_detail(r["detail_url"])); time.sleep(0.5)
        for addr, url in epcs.get(num, [])[:1]:
            row.update(epc_detail(url)); time.sleep(0.5)
        res.append(row)
    keys = sorted({k for r in res for k in r}, key=lambda k: list(res[0]).index(k) if k in res[0] else 99)
    w = csv.DictWriter(open(sys.argv[3], "w", newline=""), fieldnames=keys); w.writeheader(); w.writerows(res)
    for r in res: print({k: r.get(k) for k in ["address","band","band_effective","improvement_indicator","epc_property_type","epc_floor_area_m2","epc_date"]})
