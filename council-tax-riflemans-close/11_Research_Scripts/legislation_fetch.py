"""Fetch the text of a provision from legislation.gov.uk (latest available version).
Usage: python legislation_fetch.py ukpga/1992/14/section/21 [...]"""
import sys, re, html, requests
for p in sys.argv[1:]:
    r = requests.get(f"https://www.legislation.gov.uk/{p}", headers={"User-Agent": "Mozilla/5.0"}, allow_redirects=True)
    t = r.text
    m = re.search(r'<div[^>]*id="viewLegSnippet"[^>]*>(.*?)<div[^>]*class="interface"', t, re.S) or re.search(r'<div[^>]*id="viewLegContents"[^>]*>(.*)', t, re.S)
    body = m.group(1) if m else t
    body = re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', body, flags=re.S)
    txt = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', body)))
    print(f"===== {p}  [{r.url}]\n{txt[:6000]}\n")
