from __future__ import annotations

import json
import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol, TypeAlias
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

Scalar: TypeAlias = str | int | bool
_MAX_RESPONSE = 4 * 1024 * 1024


@dataclass(frozen=True)
class Response:
    status: int
    headers: Mapping[str, str]
    data: Any


class SendHQError(Exception):
    def __init__(self, response: Response):
        self.response = response
        self.status = response.status
        error = response.data.get("error") if isinstance(response.data, dict) else None
        self.code = error.get("type") if isinstance(error, dict) else None
        super().__init__(f"SendHQ returned HTTP {self.status}")


class TransportError(Exception):
    pass


class Transport(Protocol):
    def __call__(
        self, method: str, path: str, *, authenticated: bool,
        path_params: Mapping[str, str], body: Mapping[str, Any] | None = None,
        query: Mapping[str, Scalar] | None = None, query_names: Sequence[str] = (),
        idempotency_key: str | None = None,
    ) -> Response: ...


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _origin(value: str) -> str:
    if any(ord(char) < 33 or ord(char) == 127 for char in value) or "\\" in value:
        raise ValueError("Use an HTTPS origin or an HTTP loopback origin.")
    url = urlsplit(value)
    # Accessing port validates its range and syntax.
    port = url.port
    if (
        not url.hostname or url.username is not None or url.password is not None
        or url.path not in ("", "/") or url.query or url.fragment
        or url.netloc.endswith(":") or port == 0
        or (url.scheme != "https" and not (
            url.scheme == "http" and url.hostname in ("localhost", "127.0.0.1", "::1")
        ))
    ):
        raise ValueError("Use an HTTPS origin or an HTTP loopback origin.")
    return f"{url.scheme}://{url.netloc}"


def _approved_segment(value: str) -> str:
    if not value or value in (".", "..") or any(c in value for c in "/\\"):
        raise ValueError("Invalid path parameter.")
    return quote(value, safe="")


def _response(raw) -> Response:
    payload = raw.read(_MAX_RESPONSE + 1)
    if len(payload) > _MAX_RESPONSE:
        raise TransportError("SendHQ response exceeded the size limit.")
    try:
        body = json.loads(payload) if payload else None
    except (UnicodeDecodeError, ValueError):
        if 200 <= raw.status < 300:
            raise TransportError("SendHQ returned an invalid JSON response.") from None
        body = None
    return Response(raw.status, {key.lower(): value for key, value in raw.headers.items()}, body)


class HttpClient:
    def __init__(self, api_key: str | None, base_url: str | None, timeout: float):
        if not 0 < timeout <= 120:
            raise ValueError("timeout must be in (0, 120] seconds.")
        self._key = api_key if api_key is not None else os.environ.get("SENDHQ_API_KEY", "")
        if self._key and (not self._key.isascii() or not all(33 <= ord(c) <= 126 for c in self._key)):
            raise ValueError("Invalid API key.")
        self._origin = _origin(base_url if base_url is not None else
                               os.environ.get("SENDHQ_BASE_URL", "https://app.sendhq.app"))
        self._timeout = timeout
        self._opener = build_opener(NoRedirect())

    def invoke(
        self, method: str, path: str, *, authenticated: bool,
        path_params: Mapping[str, str], body: Mapping[str, Any] | None = None,
        query: Mapping[str, Scalar] | None = None, query_names: Sequence[str] = (),
        idempotency_key: str | None = None,
    ) -> Response:
        for name, value in path_params.items():
            path = path.replace("{" + name + "}", _approved_segment(value))
        params = query or {}
        if set(params) - set(query_names):
            raise ValueError("Unsupported query parameter.")
        suffix = urlencode({k: str(v).lower() if isinstance(v, bool) else v for k, v in params.items()})
        headers = {"Accept": "application/json"}
        if authenticated:
            if not self._key:
                raise ValueError("Set SENDHQ_API_KEY or pass api_key.")
            headers["Authorization"] = f"Bearer {self._key}"
        if idempotency_key is not None:
            if not 1 <= len(idempotency_key) <= 255 or any(
                not 33 <= ord(c) <= 126 or c == "," for c in idempotency_key
            ):
                raise ValueError("Invalid idempotency key.")
            headers["Idempotency-Key"] = idempotency_key
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(dict(body), allow_nan=False).encode("utf-8")
        request = Request(self._origin + path + ("?" + suffix if suffix else ""),
                          data=data, headers=headers, method=method)
        try:
            with self._opener.open(request, timeout=self._timeout) as raw:
                return _response(raw)
        except HTTPError as error:
            with error:
                raise SendHQError(_response(error)) from None
        except (TimeoutError, URLError, OSError):
            raise TransportError("SendHQ request failed.") from None
