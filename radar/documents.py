"""Download and review key application documents for significant applications.

Only documents listed on the official portal are fetched. Text is extracted
from PDFs and passed to the classifier's extractor; every extracted value is
annotated with the document it came from.
"""
from __future__ import annotations

import hashlib
import io
import logging
import re

from pypdf import PdfReader

from .classify import Classifier
from .http import FetchError, Http
from .models import Application

log = logging.getLogger("radar.documents")


def _rank(doc: dict, priorities: list[str]) -> int:
    label = f"{doc.get('type', '')} {doc.get('description', '')}".lower()
    for i, p in enumerate(priorities):
        if p in label:
            return i
    return len(priorities) + 1


def pdf_text(data: bytes, max_pages: int) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        return "\n".join((p.extract_text() or "") for p in reader.pages[:max_pages])
    except Exception as e:  # malformed PDFs are common on portals
        log.warning("PDF parse failed: %s", e)
        return ""


def review(app: Application, http: Http, clf: Classifier, cfg: dict, cache_dir) -> int:
    """Returns number of documents successfully reviewed."""
    dcfg = cfg["documents"]
    docs = sorted(app.document_links, key=lambda d: _rank(d, dcfg["priority_document_types"]))
    docs = [d for d in docs if _rank(d, dcfg["priority_document_types"]) <= len(dcfg["priority_document_types"])]
    reviewed = 0
    cache_dir.mkdir(parents=True, exist_ok=True)
    for d in docs[: dcfg["max_documents_per_application"]]:
        label = (d.get("type") or d.get("description") or "document").strip()[:60]
        fn = cache_dir / (hashlib.sha1(d["url"].encode()).hexdigest() + ".txt")
        if fn.exists():
            text = fn.read_text()
        else:
            try:
                r = http.get(d["url"])
            except FetchError as e:
                app.extraction_notes.append(f"Document not retrieved ({label}): {e}")
                continue
            ctype = r.headers.get("Content-Type", "")
            if "pdf" not in ctype and not r.content[:5] == b"%PDF-":
                continue
            text = pdf_text(r.content, dcfg["max_pdf_pages"])
            fn.write_text(text)
        if not text.strip():
            app.extraction_notes.append(f"Document unreadable / scanned image ({label})")
            continue
        clf.extract(app, text, f"doc: {label}")
        _parties(app, text, label)
        reviewed += 1
    return reviewed


def _parties(app: Application, text: str, label: str) -> None:
    """Pick up architect / consultant / landowner statements from document text."""
    t = re.sub(r"\s+", " ", text)
    if not app.architect:
        m = re.search(r"([A-Z][\w&.\- ]{2,50}?(?:Architects?|Architecture|Design)(?: Ltd| Limited| LLP)?)\b", t)
        if m and len(m.group(1).split()) <= 7:
            app.architect = f"{m.group(1).strip()} (from {label})"
    if not app.landowner:
        m = re.search(r"(?:land|site) is (?:owned by|in the ownership of) ([A-Z][\w&.\- ]{2,60}?)(?:[,.;(])", t)
        if m:
            app.landowner = f"{m.group(1).strip()} (stated in {label})"
    if not app.developer:
        m = re.search(r"(?:prepared|submitted) on behalf of ([A-Z][\w&.\- ]{2,60}?(?:Ltd|Limited|LLP|plc|PLC|Group|Developments?))", t)
        if m:
            app.developer = f"{m.group(1).strip()} (named in {label} – role to verify)"
