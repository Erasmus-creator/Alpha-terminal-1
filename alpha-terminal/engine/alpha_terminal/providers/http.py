"""Cached HTTP with retry, exponential backoff and a polite minimum interval per host."""
from __future__ import annotations
import hashlib
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

CACHE = Path(os.environ.get("ALPHA_CACHE", ".cache"))
UA = os.environ.get("ALPHA_USER_AGENT", "alpha-terminal/0.1 (open-source research project)")
_last: dict[str, float] = {}


def get(url: str, *, max_age=20 * 3600, tries=4, min_interval=0.15, headers=None, opener=urllib.request.urlopen, sleep=time.sleep) -> bytes:
    f = CACHE / hashlib.sha256(url.encode()).hexdigest()[:24]
    if f.exists() and time.time() - f.stat().st_mtime < max_age:
        return f.read_bytes()
    host = urlsplit(url).netloc
    for k in range(tries):
        wait = _last.get(host, 0) + min_interval - time.time()
        if wait > 0:
            sleep(wait)
        _last[host] = time.time()
        try:
            with opener(urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})}), timeout=60) as r:
                body = r.read()
            CACHE.mkdir(parents=True, exist_ok=True)
            tmp = f.with_suffix(".tmp")
            tmp.write_bytes(body)
            tmp.replace(f)
            return body
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or k == tries - 1:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if k == tries - 1:
                raise
        sleep(2 ** k)
    raise RuntimeError("unreachable")
