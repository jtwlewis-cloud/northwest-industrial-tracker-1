"""Relevance screening, categorisation and fact extraction from text.

Everything extracted here is evidence-led: a value is only populated when it
appears in the source text, and the matched snippet is kept in
`extraction_notes` so the report can show where it came from.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .models import Application

NUM = r"(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
SQM = r"(?:sq\.?\s?m(?:etres|eters)?|sqm|m2|m²|square\s+met(?:re|er)s?)\b"
SQFT = r"(?:sq\.?\s?ft|sqft|ft2|ft²|square\s+f(?:ee|oo)t)\b"
HA = r"(?:ha|hectares?)\b"
AC = r"(?:acres?)\b"


def _num(s: str) -> float:
    return float(s.replace(",", ""))


@dataclass
class Classifier:
    cfg: dict

    def __post_init__(self):
        kw = self.cfg["keywords"]
        comp = lambda xs: re.compile("|".join(f"(?:{x})" for x in xs), re.I)  # noqa: E731
        self.re_ind = comp(kw["industrial_logistics"])
        self.re_dc = comp(kw["data_centre"])
        self.re_power = comp(kw["power"])
        self.re_early = comp(kw["early_stage"])
        self.re_excl = comp(kw["exclusions"])
        self.occ_patterns = [re.compile(p) for p in kw.get("occupier_patterns", [])]
        self.power_ctx = kw.get("power_requires_context", True)
        self.sqm_sqft = self.cfg["size"]["sqm_to_sqft"]
        self.ha_ac = self.cfg["size"]["ha_to_acres"]

    # ------------------------------------------------------------------ screen
    ADDRESS_SIGNAL = re.compile(
        r"industrial estate|trading estate|business park|distribution|logistics|manufactur|factory|"
        r"\bworks\b|brickworks|mill\b|depot|warehouse|enterprise (park|zone)|\b(ltd|limited|plc)\b", re.I)
    ADDRESS_WORKS = re.compile(r"demoli|redevelop|change of use|extension|erection|outline|hybrid|"
                               r"new (building|unit)|cladding|mezzanine|external storage", re.I)
    RESIDENTIAL = re.compile(r"dwelling|\bhouses?\b|apartments?|\bflats?\b|residential|\bHMO\b|holiday let", re.I)
    DEV_CONTEXT = re.compile(
        r"erect|construct|change of use|extension|use as|use for|redevelop|demoli|outline|hybrid|reserved matters|"
        r"proposed|conversion|\b(a|\d+|two|three) new (building|unit|warehouse|factory|industrial)|sq\.?\s?m|sqm|sq\.?\s?ft|m2|\bB2\b|\bB8\b|"
        r"E\s?\(g\)|discharge|variation|lawful|installation of .{0,40}(racking|mezzanine|dock|cold stor|storage units?)|"
        r"siting|stationing|(industrial|warehouse|storage|trade|business|employment|starter) units?\b", re.I)
    MINOR_REF = re.compile(r"(/|^)(HH|HHA|HOU|FULHH|TPO|TCA|TCON|ADV|AD|LBC|PDE|WTTPO|NOT|TEL)(/|$)", re.I)

    def screen(self, text: str, address: str = "") -> bool:
        """Cheap first-pass relevance test on the headline description (and address)."""
        t = text or ""
        if address and self.ADDRESS_SIGNAL.search(address) and self.ADDRESS_WORKS.search(t) \
                and not self.re_excl.search(t) and not self.RESIDENTIAL.search(t):
            return True
        if self.re_dc.search(t):
            return True
        ind = self.re_ind.search(t) if self.DEV_CONTEXT.search(t) else None
        power = self.re_power.search(t)
        if not ind and not (power and not self.power_ctx):
            # Large anonymous employment schemes still worth catching
            # Early-stage schemes only qualify on an explicit employment/industrial signal;
            # generic "commercial units" in residential-led schemes do not.
            if not (self.re_early.search(t) and re.search(
                    r"employment (land|floorspace|development|uses|park|site)|business park|industrial|"
                    r"commercial (and|&) (employment|industrial)", t, re.I)):
                return False
        if self.re_excl.search(t):
            big = self._max_area_sqft(t)
            return bool(big and big >= 5000)
        return True

    @staticmethod
    def truncated(text: str) -> bool:
        return bool(re.search(r"(\.\.\.|…)\s*$", text or ""))

    # --------------------------------------------------------------- classify
    def categorise(self, app: Application) -> None:
        t = f"{app.description} {app.application_type or ''}"
        cats = []
        if self.re_dc.search(t):
            cats.append("Data centre")
        if re.search(r"manufactur|factory|production|bakery|food process|brewery|process(ing)? plant", t, re.I):
            cats.append("Manufacturing & production")
        if re.search(r"warehous|distribution|logistics|fulfil+ment|storage|B8|cold stor|last[- ]mile|parcel|sortation", t, re.I):
            cats.append("Industrial & logistics")
        if re.search(r"open storage|HGV|lorry|trailer|vehicle (park|compound|depot)", t, re.I):
            cats.append("Open storage & vehicle")
        if re.search(r"(cold|chilled|frozen) stor|refrigerat|temperature[- ]controlled", t, re.I):
            cats.append("Cold storage")
        if re.search(r"substation|battery|grid|\bkv\b|energy centre", t, re.I):
            cats.append("Power infrastructure")
        if re.search(r"\boutline\b|hybrid|masterplan|screening|scoping|EIA|environmental impact", t, re.I):
            cats.append("Early-stage / land")
        if re.search(r"demoli|redevelop", t, re.I):
            cats.append("Redevelopment")
        if re.search(r"extension|mezzanine", t, re.I):
            cats.append("Extension")
        if not cats:
            cats.append("Industrial & logistics" if self.re_ind.search(t) else "Other relevant")
        app.categories = list(dict.fromkeys(cats))
        app.use_classes = sorted(set(self.use_classes(t)))
        if not app.application_type:
            app.application_type = self.application_type(t)

    @staticmethod
    def use_classes(t: str) -> list[str]:
        out = []
        if re.search(r"\bB2\b", t):
            out.append("B2")
        if re.search(r"\bB8\b", t):
            out.append("B8")
        for m in re.finditer(r"E\s?\(?g\)?\s?\(?(i{1,3}|[123])\)?", t):
            v = {"1": "i", "2": "ii", "3": "iii"}.get(m.group(1), m.group(1))
            out.append(f"E(g)({v})")
        if re.search(r"sui generis", t, re.I):
            out.append("Sui generis")
        return out

    @staticmethod
    def application_type(t: str) -> str | None:
        rules = [
            (r"scoping opinion|request for (an )?(eia )?scoping", "EIA scoping request"),
            (r"screening opinion|request for (an )?(eia )?screening", "EIA screening request"),
            (r"\bhybrid\b", "Hybrid"),
            (r"reserved matters", "Reserved matters"),
            (r"\boutline\b", "Outline"),
            (r"(variation|removal) of condition|section 73|s\.?73\b", "Section 73 variation"),
            (r"discharge of condition|approval of details reserved by condition", "Discharge of conditions"),
            (r"non[- ]material amendment", "Non-material amendment"),
            (r"prior (approval|notification)", "Prior approval"),
            (r"lawful development|certificate of lawful", "Lawful development certificate"),
            (r"change of use", "Full – change of use"),
        ]
        for pat, label in rules:
            if re.search(pat, t, re.I):
                return label
        return None

    # ---------------------------------------------------------------- extract
    def _areas(self, t: str):
        """Yield (sqft, snippet, is_existing, is_additional) for every floorspace figure."""
        for m in re.finditer(rf"{NUM}\s*{SQM}|{NUM}\s*{SQFT}", t, re.I):
            if m.group(1):
                sqft = _num(m.group(1)) * self.sqm_sqft
            else:
                sqft = _num(m.group(2))
            ctx_before = t[max(0, m.start() - 60):m.start()].lower()
            ctx_after = t[m.end():m.end() + 30].lower()
            existing = bool(re.search(r"existing|demoli|currently|former", ctx_before)) and \
                not re.search(r"proposed|new|erection", ctx_before[-25:])
            additional = bool(re.search(r"extension|additional|mezzanine|increase", ctx_before + ctx_after))
            yield sqft, t[max(0, m.start() - 40):m.end() + 20].strip(), existing, additional

    def _max_area_sqft(self, t: str) -> float | None:
        vals = [a[0] for a in self._areas(t) if not a[2]]
        return max(vals) if vals else None

    def extract(self, app: Application, text: str, source_label: str) -> None:
        """Populate numeric fields from `text`. Never overwrites a value with a weaker one."""
        if not text:
            return
        t = re.sub(r"\s+", " ", text)
        proposed = [(s, snip, add) for s, snip, ex, add in self._areas(t) if not ex and s >= 500]
        existing = [(s, snip) for s, snip, ex, _ in self._areas(t) if ex and s >= 500]
        if proposed:
            s, snip, add = max(proposed, key=lambda x: x[0])
            if app.proposed_sqft is None:
                app.proposed_sqft = round(s)
                app.floorspace_basis = "proposed additional" if add else "proposed (as stated)"
                app.extraction_notes.append(f"Floorspace [{source_label}]: “…{snip}…”")
        if existing and app.existing_sqft is None:
            s, snip = max(existing, key=lambda x: x[0])
            app.existing_sqft = round(s)
            app.extraction_notes.append(f"Existing floorspace [{source_label}]: “…{snip}…”")
        if app.site_acres is None:
            m = re.search(rf"(?:site|land|area|approximately|approx\.?|c\.|circa|measuring)[^.]{{0,40}}?{NUM}\s*({HA}|{AC})", t, re.I) \
                or re.search(rf"{NUM}\s*({HA}|{AC})", t, re.I)
            if m:
                v = _num(m.group(1))
                acres = v * self.ha_ac if re.match(r"h", m.group(2), re.I) else v
                if 0.05 <= acres <= 5000:
                    app.site_acres = round(acres, 2)
                    app.extraction_notes.append(f"Site area [{source_label}]: “…{m.group(0)[-60:]}…”")
        if app.eaves_m is None:
            m = re.search(rf"{NUM}\s*m(?:etres)?\s*(?:clear\s*)?(?:internal\s*)?(?:to\s*)?(?:underside of\s*)?(?:eaves|haunch)", t, re.I) \
                or re.search(rf"(?:eaves|haunch)(?: height)?(?: of)?(?: up to| approximately| c\.)?\s*{NUM}\s*m\b", t, re.I)
            if m:
                v = _num(m.group(1))
                if 4 <= v <= 50:
                    app.eaves_m = v
                    app.extraction_notes.append(f"Eaves [{source_label}]: “…{m.group(0)}…”")
        if app.power_mw is None:
            m = re.search(rf"{NUM}\s*(MW|MVA)\b", t)
            if m and 0.5 <= _num(m.group(1)) <= 5000:
                app.power_mw = _num(m.group(1))
                app.extraction_notes.append(f"Power [{source_label}]: “…{t[max(0, m.start()-50):m.end()+20]}…”")
        if app.loading is None:
            parts = []
            for pat, lab in ((rf"{NUM}\s*(?:no\.?\s*)?dock(?: level+er)?s?", "dock levellers"),
                             (rf"{NUM}\s*(?:no\.?\s*)?(?:level access|ground level)(?: loading)? doors?", "level access doors"),
                             (rf"yard (?:depth )?of {NUM}\s*m|{NUM}\s*m(?:etre)? (?:deep )?yard", "m yard depth"),
                             (rf"{NUM}\s*(?:no\.?\s*)?HGV (?:parking )?spaces", "HGV spaces")):
                m = re.search(pat, t, re.I)
                if m:
                    num = next(g for g in m.groups() if g)
                    parts.append(f"{num} {lab}")
            if parts:
                app.loading = "; ".join(parts)
                app.extraction_notes.append(f"Loading/yard [{source_label}]: {app.loading}")
        if app.occupier is None:
            for p in self.occ_patterns:
                m = p.search(t)
                if m:
                    name = m.group(1).strip(" .,")
                    if len(name.split()) <= 8 and not re.match(r"(The|This|A|An|Use|Class)\b", name):
                        app.occupier = f"{name} (candidate – verify)"
                        app.extraction_notes.append(f"Occupier [{source_label}]: “…{m.group(0)}…”")
                        break
        if app.programme is None:
            m = re.search(r"(?:construction|development|works) (?:is |are )?(?:anticipated|expected|programmed|scheduled) to (?:commence|start|begin)[^.]{0,80}", t, re.I) \
                or re.search(r"(?:operational|completion|occupation) (?:is )?(?:anticipated|expected|targeted)[^.]{0,80}", t, re.I)
            if m:
                app.programme = m.group(0)[:160]
                app.extraction_notes.append(f"Programme [{source_label}]")
