"""A fake Bazarr and a fake webhook on localhost, so tests need no real server.

Row shapes follow Bazarr 1.6.2's GET /api/episodes/wanted and /api/movies/wanted."""

import json
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest


def lang(code, hi=False, forced=False):
    return {"name": code, "code2": code, "code3": code, "forced": forced, "hi": hi}


def ep(eid, show, num, *langs, series=1):
    return {
        "seriesTitle": show,
        "episode_number": num,
        "episodeTitle": "x",
        "missing_subtitles": list(langs),
        "sonarrSeriesId": series,
        "sonarrEpisodeId": eid,
        "sceneName": None,
        "tags": [],
        "seriesType": "standard",
    }


def movie(rid, title, *langs):
    return {"title": title, "missing_subtitles": list(langs), "radarrId": rid, "sceneName": None, "tags": []}


class Fake:
    def __init__(self):
        self.requests: list[dict] = []
        self.key = "good-key"
        self.episodes: list[dict] = []
        self.movies: list[dict] = []
        self.mode = "ok"  # ok | 500 | garbage
        self.hook_status = 204
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _reply(self, code, payload=None, raw=None):
                data = raw if raw is not None else json.dumps(payload if payload is not None else {}).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data) if code != 204 else 0))
                self.end_headers()
                if code != 204:
                    self.wfile.write(data)

            def _record(self, method):
                u = urllib.parse.urlsplit(self.path)
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                outer.requests.append(
                    {
                        "method": method,
                        "path": u.path,
                        "query": dict(urllib.parse.parse_qsl(u.query)),
                        "key": self.headers.get("X-API-KEY"),
                        "body": body,
                        "type": self.headers.get("Content-Type"),
                    }
                )
                return u.path

            def do_GET(self):
                path = self._record("GET")
                if path == "/api/system/ping":
                    return self._reply(200, {"status": "OK"})
                if self.headers.get("X-API-KEY") != outer.key:
                    return self._reply(401, {"message": "no"})
                if outer.mode == "500":
                    return self._reply(500, {"message": "no"})
                if outer.mode == "garbage":
                    return self._reply(200, raw=b"<html>")
                if path == "/api/system/status":
                    return self._reply(200, {"data": {"bazarr_version": "1.6.2"}})
                if path == "/api/episodes/wanted":
                    return self._reply(200, {"data": outer.episodes, "total": len(outer.episodes)})
                if path == "/api/movies/wanted":
                    return self._reply(200, {"data": outer.movies, "total": len(outer.movies)})
                return self._reply(404)

            def do_PATCH(self):
                path = self._record("PATCH")
                if self.headers.get("X-API-KEY") != outer.key:
                    return self._reply(401)
                return self._reply(204 if path in {"/api/episodes/subtitles", "/api/movies/subtitles"} else 404)

            def do_POST(self):
                self._record("POST")
                self._reply(outer.hook_status)

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def calls(self, method):
        return [r for r in self.requests if r["method"] == method]

    def hooks(self):
        return [json.loads(r["body"]) for r in self.calls("POST")]


@pytest.fixture
def fake():
    f = Fake()
    yield f
    f.server.shutdown()


@pytest.fixture
def env(fake, tmp_path):
    return {
        "LOMBO_SUBS_BAZARR_URL": fake.url,
        "LOMBO_SUBS_BAZARR_API_KEY": "good-key",
        "LOMBO_SUBS_WEBHOOK_URL": fake.url + "/hook",
        "LOMBO_SUBS_STATE_FILE": str(tmp_path / "data" / "state.json"),
    }
