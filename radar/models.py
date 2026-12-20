"""Core data model for a planning application record."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

ND = "Not disclosed"


@dataclass
class Application:
    authority_id: str
    reference: str
    authority_name: str = ""
    description: str = ""
    address: str = ""
    postcode: str | None = None
    received_date: str | None = None      # ISO yyyy-mm-dd
    validated_date: str | None = None     # ISO yyyy-mm-dd
    status: str | None = None
    decision: str | None = None
    application_type: str | None = None
    applicant: str | None = None
    agent: str | None = None              # planning consultant / agent on form
    developer: str | None = None
    occupier: str | None = None
    landowner: str | None = None
    architect: str | None = None
    case_officer: str | None = None
    ward: str | None = None
    url: str | None = None                # official record
    documents_url: str | None = None
    source: str = ""                      # idox | agile | planit | pins
    source_is_official: bool = True
    region: str = "north_west"
    sub_region: str = ""
    # derived
    categories: list[str] = field(default_factory=list)
    use_classes: list[str] = field(default_factory=list)
    proposed_sqft: float | None = None
    existing_sqft: float | None = None
    floorspace_basis: str | None = None   # e.g. "proposed additional", "total"
    site_acres: float | None = None
    eaves_m: float | None = None
    power_mw: float | None = None
    loading: str | None = None
    programme: str | None = None
    extraction_notes: list[str] = field(default_factory=list)
    document_links: list[dict[str, str]] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def key(self) -> str:
        return f"{self.authority_id}::{self.reference.strip().upper()}"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def best_date(self) -> str | None:
        return self.validated_date or self.received_date
