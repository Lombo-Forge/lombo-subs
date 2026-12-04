import json
import os
from pathlib import Path

import pytest

from conftest import ep, lang, movie
from lombo_subs import cli, core, notify, state
from lombo_subs.bazarr import Bazarr, BazarrError
from lombo_subs.cli import main
from lombo_subs.config import ConfigError, from_env

NOW = 2_000_000_000.0
DAY = core.DAY


def test_config_defaults_are_safe(env):
    cfg = from_env(env)
    assert cfg.dry_run is True
    assert (cfg.languages, cfg.min_days, cfg.max_searches, cfg.cooldown_hours) == (("en",), 7, 10, 72)
    assert cfg.interval_seconds == 21600
    assert from_env({**env, "LOMBO_SUBS_LANGUAGES": " EN, fr ,en"}).languages == ("en", "fr")
    assert from_env({k: v for k, v in env.items() if k != "LOMBO_SUBS_STATE_FILE"}).state_file == "/data/state.json"


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("LOMBO_SUBS_BAZARR_URL", "bazarr:6767"),
        ("LOMBO_SUBS_BAZARR_API_KEY", "changeme"),
        ("LOMBO_SUBS_WEBHOOK_URL", "ftp://x"),
        ("LOMBO_SUBS_INTERVAL_SECONDS", "5"),
        ("LOMBO_SUBS_INTERVAL_SECONDS", "soon"),
        ("LOMBO_SUBS_LANGUAGES", "english"),
        ("LOMBO_SUBS_LANGUAGES", " , "),
        ("LOMBO_SUBS_MIN_DAYS", "-1"),
        ("LOMBO_SUBS_MAX_SEARCHES_PER_RUN", "many"),
        ("LOMBO_SUBS_SEARCH_COOLDOWN_HOURS", "0"),
        ("LOMBO_SUBS_DRY_RUN", "treu"),
    ],
)
def test_config_rejects_bad_values_and_names_the_setting(env, name, value):
    with pytest.raises(ConfigError, match=name):
        from_env({**env, name: value})


def test_client_sends_the_key_and_reports_failures(fake):
    fake.movies = [movie(1, "M", lang("en")), "junk"]
    assert Bazarr(fake.url, "good-key").wanted_movies() == [fake.movies[0]]
    assert fake.requests[-1]["key"] == "good-key"
    with pytest.raises(BazarrError, match="HTTP 401 \\(API key refused\\)"):
        Bazarr(fake.url, "wrong").status()
    with pytest.raises(BazarrError):
        Bazarr("http://127.0.0.1:1", "k", timeout=1).ping()
    for fake.mode, msg in (("500", "HTTP 500"), ("garbage", "not JSON")):
        with pytest.raises(BazarrError, match=msg):
            Bazarr(fake.url, "good-key").wanted_episodes()
    fake.mode = "ok"
    with pytest.raises(BazarrError, match="unexpected answer"):
        Bazarr(fake.url, "good-key")._wanted("/api/system/status")
    with pytest.raises(BazarrError, match="unexpected answer"):
        Bazarr(fake.url + "/api/system/ping#", "good-key").status()


def test_search_is_the_wanted_page_call(fake):
    w = core.pick(
        [ep(11, "Show", "2x5", lang("en", hi=True), lang("fr"), series=3)], [movie(21, "M", lang("en"))], ("en", "fr")
    )
    bz = Bazarr(fake.url, "good-key")
    bz.search(w["episode:11"])
    bz.search(w["movie:21"])
    got = [(r["path"], r["query"], r["body"].decode(), r["type"], r["key"]) for r in fake.calls("PATCH")]
    form = "application/x-www-form-urlencoded"
    assert got == [
        (
            "/api/episodes/subtitles",
            {"seriesid": "3", "episodeid": "11"},
            "language=en&hi=true&forced=false",
            form,
            "good-key",
        ),
        (
            "/api/episodes/subtitles",
            {"seriesid": "3", "episodeid": "11"},
            "language=fr&hi=false&forced=false",
            form,
            "good-key",
        ),
        ("/api/movies/subtitles", {"radarrid": "21"}, "language=en&hi=false&forced=false", form, "good-key"),
    ]


def test_state_file_survives_damage_and_reports_unwritable(tmp_path):
    p = tmp_path / "s.json"
    for text in ("{", "[]", '{"titles": []}'):
        p.write_text(text)
        assert state.load(str(p)) == {}
    p.write_text('{"titles": {"movie:1": {"first_seen": 1}, "movie:2": 5}}')
    assert state.load(str(p)) == {"movie:1": {"first_seen": 1}}
    (tmp_path / "file").write_text("")
    with pytest.raises(state.StateError, match="STATE_FILE"):
        state.save(str(tmp_path / "file" / "s.json"), {})


def test_notify_posts_json(fake):
    notify.send(fake.url + "/hook", "hello")
    assert fake.hooks()[0] == {"content": "hello", "text": "hello"}
    with pytest.raises(notify.NotifyError):
        notify.send("http://127.0.0.1:1/hook", "x", timeout=1)


def test_doctor_passes_and_fails(env, fake, capsys, tmp_path):
    assert main(["doctor"], env) == 0
    out = capsys.readouterr().out
    assert "[FAIL]" not in out
    assert "Bazarr 1.6.2" in out
    assert "dry run" in out
    (tmp_path / "file").write_text("")
    bad = {**env, "LOMBO_SUBS_BAZARR_API_KEY": "wrong", "LOMBO_SUBS_STATE_FILE": str(tmp_path / "file" / "s.json")}
    assert main(["doctor"], bad) == 1
    out = capsys.readouterr().out
    assert "[FAIL] API key accepted: /api/system/status: HTTP 401" in out
    assert "[FAIL] state file writable" in out
    assert main(["doctor"], {**env, "LOMBO_SUBS_BAZARR_URL": "http://127.0.0.1:1"}) == 1
    assert "[FAIL] Bazarr reachable" in capsys.readouterr().out


def test_bad_settings_exit_2(capsys):
    assert main(["plan"], {}) == 2
    assert "LOMBO_SUBS_BAZARR_URL" in capsys.readouterr().err


def _old(env, fake, days=8):
    """Track two titles `days` ago, as a dry run would have."""
    fake.episodes = [ep(11, "Show", "2x5", lang("en"))]
    fake.movies = [movie(21, "Movie", lang("en")), movie(22, "French", lang("fr"))]
    cli.run_once(from_env(env), NOW - days * DAY)


def test_plan_writes_nothing_and_sends_nothing(env, fake, capsys):
    fake.movies = [movie(21, "Movie", lang("en"))]
    assert main(["plan"], env) == 0
    out = capsys.readouterr().out
    assert "0 title(s) missing en subtitles for more than 7 d" in out
    assert "1 more listed by Bazarr but not tracked yet" in out
    assert fake.calls("PATCH") == fake.calls("POST") == []
    assert not os.path.exists(from_env(env).state_file)
    _old(env, fake)
    before = Path(from_env(env).state_file).read_text()
    assert cli.plan(from_env(env), NOW) == 0
    assert "Movie (en) missing for 8 d -> search" in capsys.readouterr().out
    assert Path(from_env(env).state_file).read_text() == before
    assert fake.calls("PATCH") == fake.calls("POST") == []


def test_dry_run_keeps_clocks_but_never_searches_or_alerts(env, fake, capsys):
    _old(env, fake)
    assert cli.run_once(from_env(env), NOW) == 0
    out = capsys.readouterr().out
    assert "would search: Show S02E05" in out
    assert "would search: Movie" in out
    assert "dry run" in out
    assert fake.calls("PATCH") == fake.calls("POST") == []
    titles = state.load(from_env(env).state_file)
    assert set(titles) == {"episode:11", "movie:21"}
    assert titles["movie:21"]["first_seen"] == NOW - 8 * DAY
    assert "reported" not in titles["movie:21"]
    assert "last_search" not in titles["movie:21"]


def test_live_run_searches_reports_once_and_cools_down(env, fake, capsys):
    live = {**env, "LOMBO_SUBS_DRY_RUN": "false"}
    _old(live, fake)
    cfg = from_env(live)
    assert cli.run_once(cfg, NOW) == 0
    assert len(fake.calls("PATCH")) == 2
    assert len(fake.hooks()) == 1
    assert "Show S02E05 (en), 8 d" in fake.hooks()[0]["content"]
    assert "searched: Movie" in capsys.readouterr().out
    cli.run_once(cfg, NOW + 3600)  # an hour later: nothing new to say, still cooling down
    assert len(fake.calls("PATCH")) == 2
    assert len(fake.hooks()) == 1
    cli.run_once(cfg, NOW + 72 * 3600)  # after the cooldown: searched again, not reported again
    assert len(fake.calls("PATCH")) == 4
    assert len(fake.hooks()) == 1
    fake.movies = []  # Movie got its subtitles: forgotten
    cli.run_once(cfg, NOW + 73 * 3600)
    assert set(state.load(cfg.state_file)) == {"episode:11"}


def test_live_run_caps_searches(env, fake):
    live = {**env, "LOMBO_SUBS_DRY_RUN": "false", "LOMBO_SUBS_MAX_SEARCHES_PER_RUN": "1", "LOMBO_SUBS_WEBHOOK_URL": ""}
    _old(live, fake)
    cli.run_once(from_env(live), NOW)
    assert len(fake.calls("PATCH")) == 1
    assert fake.calls("POST") == []
    assert all(v.get("reported") for v in state.load(from_env(live).state_file).values())


def test_a_failed_alert_is_tried_again_and_searches_are_kept(env, fake):
    live = {**env, "LOMBO_SUBS_DRY_RUN": "false"}
    _old(live, fake)
    fake.hook_status = 500
    with pytest.raises(notify.NotifyError):
        cli.run_once(from_env(live), NOW)
    titles = state.load(from_env(live).state_file)
    assert all(v.get("last_search") == NOW and not v.get("reported") for v in titles.values())
    fake.hook_status = 204
    cli.run_once(from_env(live), NOW + 60)
    assert len(fake.calls("PATCH")) == 2
    assert len(fake.hooks()) == 2
    assert all(v.get("reported") for v in state.load(from_env(live).state_file).values())


def test_bazarr_down_changes_nothing_and_keeps_the_clock(env, fake, capsys):
    live = {**env, "LOMBO_SUBS_DRY_RUN": "false"}
    _old(live, fake)
    path = from_env(live).state_file
    before = Path(path).read_text()
    for fake.mode in ("500", "garbage"):
        assert main(["run"], live) == 1
        assert "nothing was changed this round" in capsys.readouterr().err
    assert main(["run"], {**live, "LOMBO_SUBS_BAZARR_API_KEY": "wrong"}) == 1
    assert "API key refused" in capsys.readouterr().err
    assert Path(path).read_text() == before
    assert fake.calls("PATCH") == fake.calls("POST") == []
    fake.mode = "ok"
    cli.run_once(from_env(live), NOW)
    assert json.loads(Path(path).read_text())["titles"]["movie:21"]["first_seen"] == NOW - 8 * DAY


def test_loop_survives_a_bad_round(env, fake, monkeypatch, capsys):
    rounds = []

    def sleep(_):
        rounds.append(1)
        if len(rounds) == 2:
            raise KeyboardInterrupt

    monkeypatch.setattr(cli.time, "sleep", sleep)
    fake.mode = "500"
    with pytest.raises(KeyboardInterrupt):
        main(["run", "--loop"], env)
    assert capsys.readouterr().err.count("[FAIL]") == 2
    fake.mode = "ok"
    assert main(["run"], env) == 0
