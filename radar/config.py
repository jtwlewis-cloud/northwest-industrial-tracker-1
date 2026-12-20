"""Configuration loading. All tunables live in config/*.yaml."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = Path(os.environ.get("RADAR_CONFIG_DIR", ROOT / "config"))


@dataclass
class Authority:
    id: str
    name: str
    sub_region: str
    region: str
    portal_system: str
    portal_url: str | None
    landing_page: str | None
    planit_area: str | None
    sources: list[str]
    url_status: str = "unverified"
    core_market: bool = False
    agile_client: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def is_adjacent(self) -> bool:
        return self.region != "north_west"


@dataclass
class Settings:
    raw: dict[str, Any]
    authorities: list[Authority]
    national_sources: list[dict[str, Any]]

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.raw.get("timezone", "Europe/London"))

    def path(self, key: str) -> Path:
        p = Path(self.raw["paths"][key])
        return p if p.is_absolute() else ROOT / p

    def __getitem__(self, key: str) -> Any:
        return self.raw[key]

    def authority(self, auth_id: str) -> Authority:
        for a in self.authorities:
            if a.id == auth_id:
                return a
        raise KeyError(auth_id)


_KNOWN = {f for f in Authority.__dataclass_fields__ if f != "extra"}


def load_settings(config_dir: Path | None = None) -> Settings:
    cdir = Path(config_dir or CONFIG_DIR)
    raw = yaml.safe_load((cdir / "settings.yaml").read_text())
    reg = yaml.safe_load((cdir / "authorities.yaml").read_text())
    auths = []
    for a in reg["authorities"]:
        known = {k: v for k, v in a.items() if k in _KNOWN}
        extra = {k: v for k, v in a.items() if k not in _KNOWN}
        auths.append(Authority(**known, extra=extra))
    ids = [a.id for a in auths]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate authority id in authorities.yaml")
    return Settings(raw=raw, authorities=auths, national_sources=reg.get("national_sources", []))
