"""Loopback GET-only reader. Never opens serial, CAN, GPIO, or Owner write routes."""
from __future__ import annotations

import json
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

ALLOWED_HOSTS = {"127.0.0.1", "::1", "localhost"}
MAX_BYTES = 1024 * 1024


class OwnerUnavailable(RuntimeError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


def _loopback(url: str) -> str:
    parsed = urlsplit(url)
    if parsed.scheme != "http" or parsed.hostname not in ALLOWED_HOSTS or parsed.username or parsed.password:
        raise OwnerUnavailable("REFUSE_NON_LOOPBACK")
    if parsed.path.rstrip("/") in {"", "/"}:
        raise OwnerUnavailable("REFUSE_EMPTY_PATH")
    return url


class LoopbackReader:
    def __init__(self, endpoints, *, timeout=0.35, cookie=None, opener=None):
        if not 0 < timeout <= 1:
            raise ValueError("invalid timeout")
        self.endpoints = {name: _loopback(url) for name, url in endpoints.items()}
        self.timeout = timeout
        self.cookie = cookie.strip() if isinstance(cookie, str) and cookie.strip() else None
        self.opener = opener if opener is not None else build_opener(ProxyHandler({}), NoRedirect())

    def get(self, name):
        url = self.endpoints[name]
        headers = {"Accept": "application/json"}
        if self.cookie and name == "telemetry":
            headers["Cookie"] = self.cookie
        request = Request(url, method="GET", headers=headers)
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                if getattr(response, "status", 200) != 200:
                    raise OwnerUnavailable(f"{name}: HTTP {response.status}")
                raw = response.read(MAX_BYTES + 1)
        except HTTPError as exc:
            raise OwnerUnavailable(f"{name}: HTTP {exc.code}") from exc
        except (URLError, OSError, ValueError, EOFError, HTTPException) as exc:
            raise OwnerUnavailable(f"{name}: {exc}") from exc
        if len(raw) > MAX_BYTES:
            raise OwnerUnavailable(f"{name}: oversized")
        try:
            value = json.loads(raw)
        except ValueError as exc:
            raise OwnerUnavailable(f"{name}: invalid JSON") from exc
        if type(value) is not dict:
            raise OwnerUnavailable(f"{name}: expected object")
        return value
