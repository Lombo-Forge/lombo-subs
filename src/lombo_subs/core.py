"""The decisions. Pure: no network, no disk, no clock (the time is passed in), so tests need no fakes.

Bazarr's wanted lists carry no date, so the first time a title is seen in a list is kept in the state
(`first_seen`) and the days count from that; a title Bazarr stops listing is forgotten.
"""

import re
from dataclasses import dataclass
from typing import Any

DAY = 86400
MAX_LINES = 20  # lines in one alert; the rest is a count
MAX_CHARS = 1900  # Discord refuses a message over 2000 characters


@dataclass(frozen=True)
class Wanted:
    kind: str  # "episode" or "movie"
    title: str  # the show or movie name
    detail: str  # what a person reads: "Show S02E05" or the movie name
    params: tuple[tuple[str, int], ...]  # the ids Bazarr's search call needs
    missing: tuple[tuple[str, bool, bool], ...]  # (code2, hi, forced) of the wanted languages still missing


@dataclass(frozen=True)
class Rules:
    min_days: int
    max_searches: int
    cooldown_hours: int


@dataclass(frozen=True)
class Item:
    key: str
    wanted: Wanted
    days: int
    search: bool = False  # a live run would ask Bazarr to search for it now

    def __str__(self) -> str:
        langs = ", ".join(
            code + (":hi" if hi else ":forced" if forced else "") for code, hi, forced in self.wanted.missing
        )
        return f"{self.wanted.detail} ({langs}) missing for {self.days} d" + (" -> search" if self.search else "")


@dataclass(frozen=True)
class Plan:
    overdue: list[Item]  # every title listed for more than min_days, oldest first
    report: list[Item]  # the overdue ones not reported yet
    search: list[Item]  # the overdue ones to search now, at most max_searches


def episode_number(s: Any) -> str:
    """Bazarr's "2x5" (season, 'x', episode) -> "S02E05"; anything else is left out."""
    m = re.fullmatch(r"\s*(\d+)x(\d+)\s*", str(s or ""))
    return f"S{int(m[1]):02d}E{int(m[2]):02d}" if m else ""


def _missing(row: dict[str, Any], languages: tuple[str, ...]) -> tuple[tuple[str, bool, bool], ...]:
    return tuple(
        (str(m.get("code2")).lower(), m.get("hi") is True, m.get("forced") is True)
        for m in row.get("missing_subtitles") or []
        if isinstance(m, dict) and str(m.get("code2") or "").lower() in languages
    )


def _id(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def pick(episodes: list[dict[str, Any]], movies: list[dict[str, Any]], languages: tuple[str, ...]) -> dict[str, Wanted]:
    """Bazarr's two wanted lists -> {key: Wanted} for what lacks one of `languages`. Rows without ids are skipped."""
    out: dict[str, Wanted] = {}
    for r in episodes:
        missing, eid, sid = _missing(r, languages), _id(r.get("sonarrEpisodeId")), _id(r.get("sonarrSeriesId"))
        if missing and eid is not None and sid is not None:
            show = str(r.get("seriesTitle") or "Unknown show")
            detail = f"{show} {episode_number(r.get('episode_number'))}".strip()
            out[f"episode:{eid}"] = Wanted("episode", show, detail, (("seriesid", sid), ("episodeid", eid)), missing)
    for r in movies:
        missing, rid = _missing(r, languages), _id(r.get("radarrId"))
        if missing and rid is not None:
            title = str(r.get("title") or "Unknown movie")
            out[f"movie:{rid}"] = Wanted("movie", title, title, (("radarrid", rid),), missing)
    return out


def track(titles: dict[str, dict[str, Any]], wanted: dict[str, Wanted], now: float) -> dict[str, dict[str, Any]]:
    """The new state: a new title starts its clock now, a listed one keeps it, one no longer listed is dropped."""
    return {k: {**titles.get(k, {"first_seen": now}), "title": w.detail} for k, w in wanted.items()}


def _first_seen(entry: dict[str, Any], now: float) -> float:
    v = entry.get("first_seen")
    return float(v) if isinstance(v, int | float) and not isinstance(v, bool) else now


def decide(titles: dict[str, dict[str, Any]], wanted: dict[str, Wanted], now: float, rules: Rules) -> Plan:
    """Titles listed for MORE than min_days, oldest first; which to report and which to search now."""
    rows = sorted(((_first_seen(titles.get(k, {}), now), w.detail, k) for k, w in wanted.items()))
    overdue_keys = [(since, k) for since, _, k in rows if since < now - rules.min_days * DAY]
    due = [
        k
        for _, k in overdue_keys
        if not isinstance(last := titles.get(k, {}).get("last_search"), int | float)
        or last <= now - rules.cooldown_hours * 3600
    ][: rules.max_searches]
    overdue = [Item(k, wanted[k], int((now - since) // DAY), k in due) for since, k in overdue_keys]
    return Plan(
        overdue,
        [i for i in overdue if not titles.get(i.key, {}).get("reported")],
        [i for i in overdue if i.search],
    )


def message(items: list[Item]) -> str:
    """The alert: one line per title, capped so a chat webhook accepts it."""
    head = f"{len(items)} title(s) have had no subtitles for a while:"
    lines = [head]
    for n, i in enumerate(items):
        line = f"- {i.wanted.detail} ({', '.join(c for c, _, _ in i.wanted.missing)}), {i.days} d"
        rest = f"...and {len(items) - n} more"
        if n == MAX_LINES or len("\n".join([*lines, line, rest])) > MAX_CHARS:
            lines.append(rest)
            break
        lines.append(line)
    return "\n".join(lines)
