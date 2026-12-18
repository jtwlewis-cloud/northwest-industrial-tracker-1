"""Immediate alerts for exceptional opportunities.

Channels (all optional, configured by environment variables):
  * Markdown alerts file (always)               reports/alerts.md
  * Teams/Slack incoming webhook                RADAR_ALERT_WEBHOOK
  * Email via SMTP                              RADAR_SMTP_HOST/_PORT/_USER/_PASS/_FROM/_TO
"""
from __future__ import annotations

import logging
import os
import smtplib
from datetime import datetime
from email.message import EmailMessage

import requests

log = logging.getLogger("radar.alerts")


def should_alert(rec: dict, cfg: dict) -> str | None:
    a = cfg["alerts"]
    if rec["score"] >= a["immediate_threshold"]:
        return f"Score {rec['score']} ≥ {a['immediate_threshold']}"
    if a.get("always_alert_data_centres") and "Data centre" in (rec.get("categories") or []):
        return "New data centre application"
    return None


def format_alert(rec: dict) -> str:
    size = f"{rec['proposed_sqft']:,.0f} sq ft" if rec.get("proposed_sqft") else (
        f"{rec['site_acres']:,.1f} acres" if rec.get("site_acres") else "size not disclosed")
    return (f"**{rec['band']} ({rec['score']}/100)** – {rec['authority_name']} {rec['reference']}\n"
            f"{rec['address']}\n{rec['description'][:400]}\n"
            f"Size: {size} | Applicant: {rec.get('applicant') or 'Not disclosed'} | "
            f"Agent: {rec.get('agent') or 'Not disclosed'}\n{rec.get('url') or ''}")


def dispatch(db, recs: list[dict], cfg: dict, alerts_file) -> list[str]:
    sent = []
    for rec in recs:
        reason = should_alert(rec, cfg)
        if not reason or db.alert_raised(rec["authority_id"], rec["reference"]):
            continue
        body = format_alert(rec)
        channels = ["file"]
        alerts_file.parent.mkdir(parents=True, exist_ok=True)
        with open(alerts_file, "a") as f:
            f.write(f"\n## {datetime.now():%Y-%m-%d %H:%M} – {reason}\n\n{body}\n")
        hook = os.environ.get(cfg["alerts"]["webhook_env"])
        if hook:
            try:
                requests.post(hook, json={"text": f"Planning Radar alert – {reason}\n\n{body}"}, timeout=20)
                channels.append("webhook")
            except requests.RequestException as e:
                log.error("Webhook alert failed: %s", e)
        p = cfg["alerts"]["smtp_env_prefix"]
        if os.environ.get(f"{p}_HOST") and os.environ.get(f"{p}_TO"):
            try:
                msg = EmailMessage()
                msg["Subject"] = f"Planning Radar: {rec['authority_name']} {rec['reference']} ({rec['score']}/100)"
                msg["From"] = os.environ.get(f"{p}_FROM", os.environ.get(f"{p}_USER", "radar@localhost"))
                msg["To"] = os.environ[f"{p}_TO"]
                msg.set_content(body)
                with smtplib.SMTP(os.environ[f"{p}_HOST"], int(os.environ.get(f"{p}_PORT", 587))) as s:
                    s.starttls()
                    if os.environ.get(f"{p}_USER"):
                        s.login(os.environ[f"{p}_USER"], os.environ.get(f"{p}_PASS", ""))
                    s.send_message(msg)
                channels.append("email")
            except (OSError, smtplib.SMTPException) as e:
                log.error("Email alert failed: %s", e)
        db.record_alert(rec["authority_id"], rec["reference"], reason, channels)
        sent.append(f"{rec['authority_id']}::{rec['reference']}")
    return sent
