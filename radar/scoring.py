"""Opportunity scoring (0–100) with a transparent rationale for every point."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .models import Application


@dataclass
class Score:
    total: int
    fee: int
    scale: int
    relevance: int
    early: int
    evidence: int
    band: str
    rationale: list[str] = field(default_factory=list)
    opportunities: list[str] = field(default_factory=list)
    action: str = ""


def _band(cfg, total):
    for b in cfg["scoring"]["bands"]:
        if total >= b["min"]:
            return b["label"]
    return cfg["scoring"]["bands"][-1]["label"]


def _pts(table, value):
    for row in table:
        if value >= row["min"]:
            return row["points"]
    return 0


def score(app: Application, cfg: dict, core_market: bool = False) -> Score:
    w = cfg["scoring"]["weights"]
    t = f"{app.description} {app.address} {app.application_type or ''}"
    cats = set(app.categories)
    atype = (app.application_type or "").lower()
    why, opps = [], []
    is_dc = "Data centre" in cats
    occupier_led = bool(app.occupier) or bool(re.search(
        r"extension to (the )?existing|existing (factory|warehouse|premises|unit)|for (its|their) own|relocat", t, re.I))
    speculative = bool(re.search(r"speculative|units? .*(B2|B8)|flexible (B2|B8|E\(g\))|industrial units|trade counter", t, re.I))
    minor_procedural = any(k in atype for k in ("discharge", "non-material", "lawful"))

    # ---- 1. Fee potential (30)
    fee = 0
    if app.source == "pins" and not is_dc and cats & {"Industrial & logistics"}:
        fee = 24; opps += ["Development agency / plot pre-let marketing", "Occupier representation for rail-served requirements",
                           "Land assembly and acquisition advice", "Investment / forward-funding advice"]
    elif is_dc:
        fee = 26; opps += ["Data centre land & power advisory", "Site acquisition/disposal", "Development consultancy"]
    elif "Early-stage / land" in cats:
        fee = 24; opps += ["Development agency instruction", "Site acquisition/disposal", "Pre-let / D&B marketing"]
    elif speculative:
        fee = 24; opps += ["Landlord leasing instruction", "Investment sale (on completion/letting)"]
    elif occupier_led:
        fee = 20; opps += ["Occupier representation", "Disposal/reletting of occupier's existing premises",
                           "Lease renewal / rent review"]
    elif "Industrial & logistics" in cats or "Manufacturing & production" in cats:
        fee = 18; opps += ["Leasing or occupier advisory (to be confirmed)"]
    elif "Redevelopment" in cats:
        fee = 16; opps += ["Alternative accommodation search for displaced occupiers", "Site disposal"]
    else:
        fee = 8
    if "Extension" in cats and not is_dc:
        fee = min(fee, 18)
        opps.append("Signals occupier growth – rent review/lease event leverage")
    m_homes = re.search(r"(\d{2,5})\s*(?:no\.?\s*)?(?:dwellings|homes|apartments|residential units)", t, re.I)
    residential_led = bool(m_homes and int(m_homes.group(1)) >= 50) and not is_dc
    if residential_led:
        fee = min(fee, 12)
        why.append(f"Residential-led scheme ({m_homes.group(1)} homes) – employment element is ancillary")
        opps = ["Employment-element disposal/pre-let (secondary)"] + opps[:1]
    if minor_procedural:
        fee = min(fee, 8); why.append("Procedural application (conditions/NMA/LDC) – limited new instruction potential")
    fee = min(fee, w["fee_potential"])

    # ---- 2. Scale (25)
    sc = cfg["scoring"]
    scale = 0
    if app.proposed_sqft:
        scale = _pts(sc["scale_sqft"], app.proposed_sqft)
        why.append(f"Proposed floorspace {app.proposed_sqft:,.0f} sq ft")
    if app.site_acres:
        scale = max(scale, _pts(sc["scale_acres"], app.site_acres))
        why.append(f"Site area {app.site_acres:,.1f} acres")
    if not app.proposed_sqft and not app.site_acres:
        scale = 8 if "Early-stage / land" in cats else 4
        why.append("Scale not disclosed in headline – documents to be reviewed")
    is_major = bool(re.search(r"\bmajor\b", f"{app.application_type or ''} {app.description[:40]}", re.I)
                    or re.search(r"(FULM|MAJ|MAJOR|OUTM|REMM)\b", app.reference or ""))
    if is_major and not app.proposed_sqft and not app.site_acres:
        scale = max(scale, 9)   # statutory major: ≥1,000 sq m (10,764 sq ft) or ≥1 ha
        why.append("Major application (≥1,000 sq m / ≥1 ha by definition) – exact size not disclosed")
    if app.source == "pins" and cats & {"Industrial & logistics"}:
        scale = max(scale, 20)
        why.append("NSIP-scale logistics / rail freight scheme")
    if is_dc:
        scale = max(scale, sc["data_centre_min_scale"])
        if app.power_mw and app.power_mw >= 50:
            scale = w["scale"]
    scale = min(scale, w["scale"])

    # ---- 3. Relevance to C&W (20)
    rel = 6
    tier1 = [x for x in cfg["core_locations"]["tier1"] if re.search(rf"\b{re.escape(x)}\b", t, re.I)]
    tier2 = [x for x in cfg["core_locations"]["tier2"] if re.search(rf"\b{re.escape(x)}\b", t, re.I)]
    if tier1:
        rel += 8; why.append(f"Core logistics location: {', '.join(tier1[:3])}")
    elif core_market:
        rel += 6; why.append("Authority covers a core NW logistics market")
    elif tier2:
        rel += 4
    if cats & {"Industrial & logistics", "Data centre", "Cold storage"}:
        rel += 5
    elif cats & {"Manufacturing & production", "Open storage & vehicle"}:
        rel += 3
    if app.region != "north_west":
        rel -= 3
    if residential_led:
        rel = min(rel, 10)
    rel = max(0, min(rel, w["relevance"]))

    # ---- 4. Early engagement (15)
    early_map = [("scoping", 15), ("screening", 15), ("hybrid", 13), ("outline", 13),
                 ("development consent", 13), ("full", 10), ("change of use", 9), ("reserved", 7),
                 ("section 73", 5), ("prior", 5), ("discharge", 2), ("non-material", 1)]
    early = next((p for k, p in early_map if k in atype), 10)
    st = (app.status or "").lower()
    if any(k in st for k in ("approved", "granted", "permitted", "decided")):
        early = min(early, 6)
    if any(k in st for k in ("refused", "withdrawn")):
        early = min(early, 3)
    early = min(early, w["early_engagement"])

    # ---- 5. Evidence quality (10)
    ev = 3 if app.source_is_official else 1
    ev += 2 if app.applicant else 0
    ev += 2 if app.document_links else 0
    ev += 1 if app.validated_date else 0
    ev += 1 if (app.proposed_sqft or app.site_acres) else 0
    ev += 1 if app.agent else 0
    ev = min(ev, w["evidence_quality"])

    total = int(fee + scale + rel + early + ev)
    band = _band(cfg, total)
    if band.startswith("Priority 1"):
        action = "Immediate: identify applicant/landowner decision-maker; brief team; approach within 48 hours."
    elif band.startswith("Priority 2"):
        action = "Investigate: review documents, map ownership and occupier; prepare approach."
    elif band.startswith("Priority 3"):
        action = "Monitor for determination, documents and named occupier."
    else:
        action = "Market intelligence – record only."
    return Score(total, int(fee), int(scale), int(rel), int(early), int(ev), band, why,
                 list(dict.fromkeys(opps)), action)
