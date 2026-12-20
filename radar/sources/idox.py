"""Idox Public Access adapter ("online-applications").

Used by the majority of North West LPAs. Searches the advanced search by
validated date range, pages through results, then fetches summary, details
and documents tabs only for applications that pass the relevance screen
(to keep load on council servers low).
"""
from __future__ import annotations

import logging
import re
from datetime import date, timedelta
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..config import Authority
from ..dates import parse_date
from ..http import FetchError
from ..models import Application
from .base import Adapter, SourceResult

log = logging.getLogger("radar.idox")

TOO_MANY = re.compile(r"too many results", re.I)


def _clean(t: str | None) -> str:
    return re.sub(r"\s+", " ", t or "").strip()


def parse_results(html: str, base: str) -> tuple[list[dict], str | None]:
    """Return (rows, next_page_url) from an Idox search results page."""
    soup = BeautifulSoup(html, "lxml")
    rows = []
    for li in soup.select("li.searchresult"):
        a = li.select_one("a")
        if not a:
            continue
        meta = _clean(li.select_one(".metaInfo").get_text(" ")) if li.select_one(".metaInfo") else ""
        row = {
            "description": _clean(a.get_text(" ")),
            "url": urljoin(base + "/", a.get("href", "")),
            "address": _clean(li.select_one(".address").get_text(" ")) if li.select_one(".address") else "",
            "meta": meta,
        }
        for label, key in (("Ref. No", "reference"), ("Received", "received"),
                           ("Validated", "validated"), ("Status", "status")):
            m = re.search(rf"{label}\s*:\s*([^|·]+)", meta)
            if m:
                row[key] = _clean(m.group(1))
        rows.append(row)
    nxt = soup.select_one("a.next")
    return rows, (urljoin(base + "/", nxt["href"]) if nxt and nxt.get("href") else None)


def parse_table(html: str) -> dict[str, str]:
    soup = BeautifulSoup(html, "lxml")
    out = {}
    for tr in soup.select("table tr"):
        th, td = tr.find("th"), tr.find("td")
        if th and td:
            out[_clean(th.get_text(" "))] = _clean(td.get_text(" "))
    return out


def parse_documents(html: str, base: str) -> list[dict[str, str]]:
    soup = BeautifulSoup(html, "lxml")
    table = soup.select_one("table#Documents") or soup.select_one("table")
    docs = []
    if not table:
        return docs
    headers = [_clean(th.get_text(" ")).lower() for th in table.select("tr th")]
    for tr in table.select("tr"):
        tds = tr.find_all("td")
        if not tds:
            continue
        link = tr.select_one("a[href*='/files/'], a[href*='document'], a[href$='.pdf']")
        if not link:
            continue
        cells = {headers[i] if i < len(headers) else f"c{i}": _clean(td.get_text(" ")) for i, td in enumerate(tds)}
        docs.append({
            "type": next((v for k, v in cells.items() if "type" in k), ""),
            "description": next((v for k, v in cells.items() if "description" in k), ""),
            "date": next((v for k, v in cells.items() if "date" in k), ""),
            "url": urljoin(base + "/", link["href"]),
        })
    return docs


def _paging_form(html: str, base: str):
    """Locate the results-page form that carries searchCriteria.page; return (action, fields)."""
    soup = BeautifulSoup(html, "lxml")
    for f in soup.find_all("form"):
        if f.find(attrs={"name": "searchCriteria.page"}):
            fields = {i["name"]: i.get("value", "") for i in f.find_all("input")
                      if i.get("name") and i.get("type") != "submit"}
            for sel in f.find_all("select"):
                opt = sel.find("option", selected=True) or sel.find("option")
                if sel.get("name") and opt:
                    fields[sel["name"]] = opt.get("value", "")
            action = urljoin(base + "/", f.get("action") or "pagedSearchResults.do")
            return action, fields
    return None


class IdoxAdapter(Adapter):
    name = "idox"
    official = True

    def _csrf(self, base: str) -> str | None:
        r = self.http.get(f"{base}/search.do?action=advanced&searchType=Application")
        soup = BeautifulSoup(r.text, "lxml")
        tok = soup.select_one("input[name=_csrf]")
        return tok["value"] if tok else None

    def _search_range(self, base: str, start: date, end: date) -> list[dict]:
        csrf = self._csrf(base)
        data = {
            "searchType": "Application",
            "caseAddressType": "Application",
            "date(applicationValidatedStart)": start.strftime("%d/%m/%Y"),
            "date(applicationValidatedEnd)": end.strftime("%d/%m/%Y"),
        }
        if csrf:
            data["_csrf"] = csrf
        r = self.http.post(f"{base}/advancedSearchResults.do?action=firstPage", data=data)
        if TOO_MANY.search(r.text):
            if start >= end:
                raise FetchError(f"Idox returned 'too many results' for single day {start}")
            mid = start + (end - start) // 2
            return self._search_range(base, start, mid) + self._search_range(base, mid + timedelta(days=1), end)
        if "searchresult" not in r.text and re.search(r"no results found", r.text, re.I):
            return []
        if "searchresult" not in r.text and "searchResults" not in r.text:
            raise FetchError("Unexpected Idox response (no results container) – portal layout or access changed")
        # Re-submit the results page's own paging form at 100 per page, then walk pages.
        rows, _ = parse_results(r.text, base)
        form = _paging_form(r.text, base)
        if form:
            action, fields = form
            fields["searchCriteria.resultsPerPage"] = "100"
            page = 1
            rows = []
            while page <= self.settings["http"]["max_result_pages"]:
                fields["searchCriteria.page"] = str(page)
                rp = self.http.post(action, data=fields)
                batch, _ = parse_results(rp.text, base)
                rows += batch
                if len(batch) < 100:
                    break
                nf = _paging_form(rp.text, base)
                if nf:
                    fields.update({k: v for k, v in nf[1].items() if k == "_csrf"})
                page += 1
        return rows

    def search(self, auth: Authority, start: date, end: date, screen) -> SourceResult:
        res = SourceResult(auth.id, self.name, ok=False, official=True)
        if not auth.portal_url:
            res.error = "No Idox portal URL configured"
            return res
        base = auth.portal_url.rstrip("/")
        try:
            rows = self._search_range(base, start, end)
        except FetchError as e:
            res.error = str(e)
            return res
        res.scanned = len(rows)
        for row in rows:
            if not row.get("reference"):
                continue
            app = Application(
                authority_id=auth.id, authority_name=auth.name, reference=row["reference"],
                description=row["description"], address=row["address"],
                received_date=parse_date(row.get("received")),
                validated_date=parse_date(row.get("validated")),
                status=row.get("status"), url=row["url"], source=self.name,
                source_is_official=True, region=auth.region, sub_region=auth.sub_region,
            )
            if screen(app.description, app.address):
                res.applications.append(app)
            elif self._truncated(app.description) and not self._minor(app.reference):
                full = self._full_proposal(app.url)
                if full:
                    app.description = full
                    res.notes.append(f"Full proposal fetched for truncated {app.reference}")
                    if screen(app.description, app.address):
                        res.applications.append(app)
        res.ok = True
        return res

    @staticmethod
    def _truncated(t):
        from ..classify import Classifier
        return Classifier.truncated(t)

    @staticmethod
    def _minor(ref):
        from ..classify import Classifier
        return bool(Classifier.MINOR_REF.search(ref or ""))

    def _full_proposal(self, url: str) -> str | None:
        try:
            return parse_table(self.http.get(url).text).get("Proposal")
        except FetchError:
            return None

    def enrich(self, auth: Authority, app: Application) -> None:
        if not app.url or "keyVal=" not in app.url:
            return
        key = re.search(r"keyVal=([^&]+)", app.url).group(1)
        base = auth.portal_url.rstrip("/")
        try:
            summ = parse_table(self.http.get(f"{base}/applicationDetails.do?activeTab=summary&keyVal={key}").text)
            det = parse_table(self.http.get(f"{base}/applicationDetails.do?activeTab=details&keyVal={key}").text)
        except FetchError as e:
            app.extraction_notes.append(f"Detail tabs not retrieved: {e}")
            return
        app.received_date = parse_date(summ.get("Application Received")) or app.received_date
        app.validated_date = parse_date(summ.get("Application Validated")) or app.validated_date
        app.status = summ.get("Status") or app.status
        app.decision = summ.get("Decision") or app.decision
        app.address = summ.get("Address") or app.address
        app.description = summ.get("Proposal") or app.description
        app.application_type = det.get("Application Type") or app.application_type
        app.applicant = det.get("Applicant Name") or app.applicant
        agent = " – ".join(x for x in (det.get("Agent Company Name"), det.get("Agent Name")) if x)
        app.agent = agent or app.agent
        app.case_officer = det.get("Case Officer")
        app.ward = det.get("Ward")
        app.raw["idox_summary"], app.raw["idox_details"] = summ, det
        app.documents_url = f"{base}/applicationDetails.do?activeTab=documents&keyVal={key}"
        try:
            app.document_links = parse_documents(self.http.get(app.documents_url).text, base)
        except FetchError as e:
            app.extraction_notes.append(f"Documents tab not retrieved: {e}")
