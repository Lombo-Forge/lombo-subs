"""A small Bazarr client, standard library only.

Authentication is Bazarr's API key (Settings > General > Security) in the X-API-KEY header.
Every failure becomes a BazarrError with a short message, so callers print it instead of crashing.
"""

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, cast

from .core import Wanted


class BazarrError(Exception):
    """A request failed. The message names the path and the reason."""


class Bazarr:
    def __init__(self, base_url: str, api_key: str, timeout: float = 30):
        self.base = base_url.rstrip("/")
        self.key = api_key
        self.timeout = timeout

    def _call(
        self, method: str, path: str, query: dict[str, Any] | None = None, form: dict[str, str] | None = None
    ) -> Any:
        url = self.base + path + ("?" + urllib.parse.urlencode(query) if query else "")
        body = urllib.parse.urlencode(form).encode() if form is not None else None
        # S310 is silenced here and below: config.py only accepts http(s) URLs.
        req = urllib.request.Request(url, data=body, method=method, headers={"X-API-KEY": self.key})  # noqa: S310
        if body is not None:
            req.add_header("Content-Type", "application/x-www-form-urlencoded")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:  # noqa: S310
                raw = resp.read()
        except urllib.error.HTTPError as e:
            hint = " (API key refused)" if e.code == 401 else ""
            raise BazarrError(f"{path}: HTTP {e.code}{hint}") from e
        except (urllib.error.URLError, OSError) as e:
            raise BazarrError(f"{path}: {e}") from e
        try:
            return json.loads(raw) if raw else None
        except ValueError as e:
            raise BazarrError(f"{path}: not JSON (is this Bazarr's address?)") from e

    def ping(self) -> None:
        """Needs no key, so it tells 'unreachable' apart from 'bad key'."""
        self._call("GET", "/api/system/ping")

    def status(self) -> dict[str, Any]:
        """Needs a valid key."""
        data = self._call("GET", "/api/system/status")
        if not isinstance(data, dict) or not isinstance(data.get("data"), dict):
            raise BazarrError("/api/system/status: unexpected answer")
        return cast(dict[str, Any], data["data"])

    def _wanted(self, path: str) -> list[dict[str, Any]]:
        data = self._call("GET", path)
        rows = data.get("data") if isinstance(data, dict) else None
        if not isinstance(rows, list):
            raise BazarrError(f"{path}: unexpected answer")
        return [r for r in rows if isinstance(r, dict)]

    def wanted_episodes(self) -> list[dict[str, Any]]:
        return self._wanted("/api/episodes/wanted")

    def wanted_movies(self) -> list[dict[str, Any]]:
        return self._wanted("/api/movies/wanted")

    def search(self, w: Wanted) -> None:
        """What the search button next to each missing language on Bazarr's Wanted page does. Bazarr answers 204 at
        once and runs the search as a job in its own queue."""
        path = "/api/episodes/subtitles" if w.kind == "episode" else "/api/movies/subtitles"
        for code, hi, forced in w.missing:
            form = {"language": code, "hi": str(hi).lower(), "forced": str(forced).lower()}
            self._call("PATCH", path, dict(w.params), form)
