"""Polite HTTP client with retry, back-off and request logging."""
from __future__ import annotations

import logging
import time

import requests

log = logging.getLogger("radar.http")


class FetchError(RuntimeError):
    """Raised when a source cannot be reached or returns an unusable response."""

    def __init__(self, msg: str, status: int | None = None):
        super().__init__(msg)
        self.status = status


class Http:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.s = requests.Session()
        self.s.headers.update({
            "User-Agent": cfg.get("user_agent", "NW-Planning-Radar/1.0"),
            "Accept-Language": "en-GB,en;q=0.9",
        })
        self.timeout = cfg.get("timeout_seconds", 45)
        self.delay = cfg.get("delay_between_requests", 1.5)
        self.retries = cfg.get("max_retries", 3)
        self._last = 0.0
        self.requests_made = 0

    def _wait(self):
        gap = time.monotonic() - self._last
        if gap < self.delay:
            time.sleep(self.delay - gap)
        self._last = time.monotonic()

    def request(self, method: str, url: str, **kw) -> requests.Response:
        kw.setdefault("timeout", self.timeout)
        err: Exception | None = None
        for attempt in range(1, self.retries + 1):
            self._wait()
            try:
                r = self.s.request(method, url, **kw)
                self.requests_made += 1
                if r.status_code >= 400:
                    raise FetchError(f"HTTP {r.status_code} from {url}", r.status_code)
                return r
            except (requests.RequestException, FetchError) as e:
                err = e
                st = getattr(e, "status", None)
                if st and 400 <= st < 500 and st != 429:
                    break  # client errors will not improve on retry
                log.warning("attempt %s/%s failed for %s: %s", attempt, self.retries, url, e)
                time.sleep(min(2 ** attempt, 20))
        raise FetchError(str(err))

    def get(self, url: str, **kw) -> requests.Response:
        return self.request("GET", url, **kw)

    def post(self, url: str, **kw) -> requests.Response:
        return self.request("POST", url, **kw)
