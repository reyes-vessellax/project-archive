"""HTTPS for the packaged app.

The Python bundled inside the app can't see the operating system's certificate store, so plain urllib
fails every HTTPS connection there ("couldn't reach the server"), even though it works when run from source.
Every outgoing HTTPS request goes through `urlopen` here, which verifies against certifi's CA bundle.
"""
from __future__ import annotations

import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

_ctx: ssl.SSLContext | None = None


def ssl_context() -> ssl.SSLContext:
    global _ctx
    if _ctx is None:
        try:
            import certifi
            _ctx = ssl.create_default_context(cafile=certifi.where())
        except Exception:                                   # certifi missing: fall back to the system defaults
            _ctx = ssl.create_default_context()
    return _ctx


class _HttpsOnlyRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not str(newurl).lower().startswith("https://"):
            raise urllib.error.URLError(f"refused a redirect away from https ({newurl[:60]})")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


# Hosts that ask for a request rate (MusicBrainz: about one a second per IP, or 503s and eventually a block;
# Discogs: 25 a minute without a token). Shared by every caller in the app: tag lookups during up to five parallel
# checks, Discover, and the crate rows all draw on the same per-host spacing.
POLITE_GAP_S = {"musicbrainz.org": 1.1, "api.discogs.com": 2.5}
_pace_lock = threading.Lock()
_next_at: dict[str, float] = {}


def pace(host: str, gap: float | None = None, clock=time.monotonic, sleep=time.sleep) -> float:
    """Wait for this host's next free slot. Slots are handed out under a lock but waited for outside it, so one
    slow host never holds up requests to another. Returns the seconds waited."""
    gap = POLITE_GAP_S.get(host, 0.0) if gap is None else gap
    if gap <= 0:
        return 0.0
    with _pace_lock:
        now = clock()
        at = max(now, _next_at.get(host, 0.0))
        _next_at[host] = at + gap
    wait = at - now
    if wait > 0:
        sleep(wait)
    return max(0.0, wait)


def _host(req) -> str:
    url = req.full_url if hasattr(req, "full_url") else str(req)
    return (urllib.parse.urlsplit(url).hostname or "").lower()


def urlopen(req, timeout: float = 15.0, https_only: bool = False):
    """urllib.request.urlopen with verified HTTPS that works inside the packaged app (redirects followed).
    https_only: every redirect must stay on https too (the updater). Rate-limited hosts are spaced (POLITE_GAP_S)."""
    pace(_host(req))
    handlers = [urllib.request.HTTPSHandler(context=ssl_context())]
    if https_only:
        handlers.append(_HttpsOnlyRedirects())
    opener = urllib.request.build_opener(*handlers)
    return opener.open(req, timeout=timeout)
