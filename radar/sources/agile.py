"""Agile Applications adapter (JSON API used by Flintshire and other Welsh LPAs)."""
from __future__ import annotations

from datetime import date

from ..config import Authority
from ..dates import parse_date
from ..http import FetchError
from ..models import Application
from .base import Adapter, SourceResult

API = "https://planningapi.agileapplications.co.uk/api/application/search"


class AgileAdapter(Adapter):
    name = "agile"
    official = True

    def search(self, auth: Authority, start: date, end: date, screen) -> SourceResult:
        res = SourceResult(auth.id, self.name, ok=False)
        if not auth.agile_client:
            res.error = "No agile_client configured"
            return res
        headers = {"x-client": auth.agile_client, "x-product": "CITIZENPORTAL", "x-service": "PA",
                   "Accept": "application/json"}
        params = {"validDateFrom": start.isoformat(), "validDateTo": end.isoformat()}
        try:
            data = self.http.get(API, params=params, headers=headers).json()
        except (FetchError, ValueError) as e:
            res.error = f"Agile API: {e}"
            return res
        results = data.get("results", data if isinstance(data, list) else [])
        res.scanned = len(results)
        portal = (auth.portal_url or "").rstrip("/")
        for r in results:
            ref = r.get("reference")
            if not ref:
                continue
            app = Application(
                authority_id=auth.id, authority_name=auth.name, reference=ref,
                description=r.get("proposal") or "", address=r.get("location") or "",
                received_date=parse_date(r.get("registrationDate") or r.get("receivedDate")),
                validated_date=parse_date(r.get("validDate")),
                status=r.get("statusText") or r.get("status"),
                decision=r.get("decisionText"),
                application_type=r.get("applicationType") or r.get("applicationTypeText"),
                applicant=" ".join(x for x in (r.get("applicantForename"), r.get("applicantSurname"),
                                                r.get("applicantCompany")) if x) or None,
                agent=r.get("agentCompany") or r.get("agentName"),
                url=f"{portal}/application-details/{r.get('id')}" if r.get("id") else portal,
                source=self.name, source_is_official=True, region=auth.region,
                sub_region=auth.sub_region, raw={"agile": r},
            )
            if screen(app.description, app.address):
                res.applications.append(app)
        res.ok = True
        return res
