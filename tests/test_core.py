"""The pure rules, ported from the source's tests: first_seen, the strict day boundary, forgetting, languages."""

from conftest import ep, lang, movie
from lombo_subs import core

NOW = 2_000_000_000.0
DAY = core.DAY
RULES = core.Rules(min_days=7, max_searches=10, cooldown_hours=72)
EN = ("en",)


def test_episode_number():
    assert core.episode_number("2x5") == "S02E05"
    assert core.episode_number(" 10x123 ") == "S10E123"
    assert core.episode_number("") == core.episode_number(None) == core.episode_number("S1") == ""


def test_pick_keeps_wanted_languages_only_and_the_ids_a_search_needs():
    w = core.pick(
        [
            ep(1, "Fr", "1x1", lang("fr")),
            ep(2, "Both", "1x1", lang("fr"), lang("en")),
            ep(3, "Hi", "1x1", lang("en", hi=True)),
            ep(4, "Nothing", "1x1"),
        ],
        [movie(5, "Fr movie", lang("fr")), movie(6, "En movie", lang("EN", forced=True))],
        EN,
    )
    assert set(w) == {"episode:2", "episode:3", "movie:6"}
    assert w["episode:2"] == core.Wanted(
        "episode", "Both", "Both S01E01", (("seriesid", 1), ("episodeid", 2)), (("en", False, False),)
    )
    assert w["episode:3"].missing == (("en", True, False),)
    assert w["movie:6"].params == (("radarrid", 6),)
    assert w["movie:6"].missing == (("en", False, True),)
    assert set(core.pick([ep(1, "Fr", "1x1", lang("fr"))], [], ("en", "fr"))) == {"episode:1"}


def test_pick_skips_rows_without_ids_and_names_unknown_titles():
    rows = [ep(None, "A", "1x1", lang("en")), ep(True, "B", "1x1", lang("en")), ep(7, None, "", lang("en"))]
    w = core.pick(rows, [movie("9", "C", lang("en")), movie(8, "", lang("en"))], EN)
    assert set(w) == {"episode:7", "movie:8"}
    assert w["episode:7"].detail == "Unknown show"
    assert w["movie:8"].title == "Unknown movie"


def test_a_new_title_gets_first_seen_and_keeps_it():
    w = core.pick([ep(11, "Show", "2x5", lang("en"))], [], EN)
    t = core.track({}, w, NOW)
    t = core.track(t, w, NOW + 3 * DAY)
    assert t == {"episode:11": {"first_seen": NOW, "title": "Show S02E05"}}


def test_strictly_more_than_min_days():
    w = core.pick([], [movie(21, "Movie", lang("en"))], EN)
    t = core.track({}, w, NOW)
    assert core.decide(t, w, NOW + 7 * DAY, RULES).overdue == []  # exactly 7 days: not yet
    p = core.decide(t, w, NOW + 7 * DAY + 1, RULES)
    assert [(i.key, i.days, i.search) for i in p.overdue] == [("movie:21", 7, True)]
    assert p.report == p.search == p.overdue
    assert str(p.overdue[0]) == "Movie (en) missing for 7 d -> search"


def test_titles_that_disappear_are_dropped_and_a_return_starts_over():
    both = core.pick([ep(11, "Show", "1x1", lang("en")), ep(12, "Show", "1x2", lang("en"))], [], EN)
    t = core.track({}, both, NOW)
    t = core.track(t, core.pick([ep(11, "Show", "1x1", lang("en"))], [], EN), NOW + 10 * DAY)
    assert list(t) == ["episode:11"]
    t = core.track(t, both, NOW + 11 * DAY)
    assert t["episode:12"]["first_seen"] == NOW + 11 * DAY
    assert [i.key for i in core.decide(t, both, NOW + 11 * DAY, RULES).overdue] == ["episode:11"]


def test_oldest_first_cap_and_cooldown():
    w = core.pick([ep(100 + i, f"Show {i:03d}", "1x1", lang("en")) for i in range(30)], [], EN)
    t = core.track({}, w, NOW)
    t["episode:105"]["first_seen"] = NOW - 30 * DAY
    t["episode:100"]["last_search"] = NOW + 9 * DAY - 71 * 3600  # searched 71 h ago: still cooling down
    t["episode:101"]["last_search"] = NOW + 9 * DAY - 72 * 3600  # 72 h ago: due again
    t["episode:102"]["reported"] = True
    p = core.decide(t, w, NOW + 9 * DAY, RULES)
    assert len(p.overdue) == 30
    assert p.overdue[0].key == "episode:105"
    assert p.overdue[0].days == 39
    assert p.overdue[1].wanted.detail == "Show 000 S01E01"
    assert [i.key for i in p.search] == [
        "episode:105",
        "episode:101",
        *[f"episode:{n}" for n in range(102, 111) if n != 105],
    ]
    assert len(p.search) == RULES.max_searches
    assert "episode:100" not in {i.key for i in p.search}
    assert len(p.report) == 29
    assert "episode:102" not in {i.key for i in p.report}
    assert core.decide(t, w, NOW + 9 * DAY, core.Rules(7, 0, 72)).search == []


def test_a_damaged_first_seen_counts_from_now():
    w = core.pick([], [movie(1, "M", lang("en"))], EN)
    assert core.decide({"movie:1": {"first_seen": "x"}}, w, NOW, core.Rules(0, 1, 1)).overdue == []


def test_message_is_capped_for_chat_webhooks():
    w = core.pick([], [movie(i, f"Movie {i}", lang("en")) for i in range(50)], EN)
    p = core.decide(core.track({}, w, NOW), w, NOW + 8 * DAY, RULES)
    text = core.message(p.overdue)
    assert text.startswith("50 title(s)")
    assert text.endswith("...and 30 more")
    assert len(text.splitlines()) == 22
    long = core.pick([], [movie(i, "x" * 300, lang("en")) for i in range(10)], EN)
    text = core.message(core.decide(core.track({}, long, NOW), long, NOW + 8 * DAY, RULES).overdue)
    assert len(text) <= core.MAX_CHARS
    assert text.endswith("more")
