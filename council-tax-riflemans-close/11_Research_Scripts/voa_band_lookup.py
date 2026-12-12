"""Query the public VOA 'Check your Council Tax band' service by postcode.
Usage: python voa_band_lookup.py "SK9 6DU" [more postcodes...]  -> CSV to stdout
Uses only the public search form (no authentication, no CAPTCHA bypass)."""
import sys, re, html, csv, time, requests
BASE = "https://www.tax.service.gov.uk/check-council-tax-band"
UA = {"User-Agent": "Mozilla/5.0 (research script)"}

def clean(s): return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())

def search(postcode, sess):
    out, page = [], 1  # VOA pages are 1-indexed (page 0 repeats page 1)
    r = sess.get(f"{BASE}/search-council-tax-advanced", headers=UA)
    tok = re.search(r'name="csrfToken" value="([^"]+)"', r.text).group(1)
    while True:
        data = {"csrfToken": tok, "page": str(page), "postcode": postcode,
                "propertyName": "", "street": "", "town": "", "filters.localAuthority": "",
                "filters.bandStatus": "", "filters.localAuthorityReferenceNumber": "",
                "filters.courtCode": "", "filters.propertyUse": ""}
        r = sess.post(f"{BASE}/search-council-tax-advanced", data=data, headers=UA)
        t = r.text
        rows = re.findall(r'<tr class="govuk-table__row">(.*?)</tr>', t, re.S)
        got = 0
        for row in rows:
            cells = [clean(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)]
            link = re.search(r'href="([^"]*property/[^"]+)"', row)
            if len(cells) >= 2 and cells[0] != "Address":
                out.append(cells + [("https://www.tax.service.gov.uk" + html.unescape(link.group(1))) if link else ""])
                got += 1
        nxt = re.search(r'rel="next"', t)
        if not got or not nxt: break
        page += 1; time.sleep(1)
    return out, t

if __name__ == "__main__":
    s = requests.Session(); w = csv.writer(sys.stdout)
    w.writerow(["postcode_query", "address", "band", "local_authority_or_other", "detail_url"])
    for pc in sys.argv[1:]:
        rows, last = search(pc, s)
        if not rows: sys.stderr.write(f"no rows for {pc}\n"); open("/tmp/claude-0/s/786626976881/scratchpad/raw/voa_last.html","w").write(last)
        for r in rows: w.writerow([pc] + r)
        time.sleep(1)
