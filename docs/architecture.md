# How it is built

## Contents

- [The shape](#the-shape)
- [Contracts](#contracts)
- [The state file](#the-state-file)
- [What each command prints](#what-each-command-prints)
- [Safe by default](#safe-by-default)
- [Settings](#settings)
- [Adding a Bazarr call](#adding-a-bazarr-call)

## The shape

```
Bazarr  <--  bazarr.py  -->  cli.py  -->  core.py (decides)
                               |  \-->  notify.py  -->  your webhook
                               \----->  state.py (JSON file)
```

`cli.py` reads Bazarr's two wanted lists and the state file, hands plain data to `core.py`, then acts on the answer.
`core.py` never touches the network, the disk or the clock (the time is passed in).

## Contracts

| Module | Gets | Returns | Touches |
|---|---|---|---|
| `core.py` `pick(episodes, movies, languages)` | Bazarr's two wanted lists (rows as Bazarr sends them), the wanted language codes | `{key: Wanted}`; `key` is `episode:<sonarrEpisodeId>` or `movie:<radarrId>`; `Wanted` has `kind`, `title`, `detail`, `params` (the ids a search needs) and `missing` (the matching `(code2, hi, forced)` entries) | nothing |
| `core.py` `track(titles, wanted, now)` | the `titles` part of the state, what Bazarr lists now, the time | the new `titles`: a new title gets `first_seen = now`, a listed one keeps its clock, one Bazarr stops listing is dropped | nothing |
| `core.py` `decide(titles, wanted, now, rules)` | the tracked titles, what Bazarr lists, the time, `Rules(min_days, max_searches, cooldown_hours)` | `Plan(overdue, report, search)`: every title listed **more than** `min_days`, oldest first; the overdue ones not yet reported; the overdue ones whose last search is older than the cooldown, oldest first, at most `max_searches` | nothing |
| `core.py` `episode_number(s)` | Bazarr's `"2x5"` | `"S02E05"`, or `""` for anything else | nothing |
| `core.py` `message(items)` | the titles to report | the alert text, at most 20 lines and under 1900 characters | nothing |
| `bazarr.py` `Bazarr` | URL, API key | `ping()`, `status()`, `wanted_episodes()`, `wanted_movies()`, `search(Wanted)`; any failure is `BazarrError("<path>: <reason>")` | network |
| `state.py` | the state file path | `load()` (missing or damaged = fresh), `save()` (atomic), `StateError` when it cannot be written | disk |
| `notify.py` | webhook URL, text | posts JSON `{"content", "text"}`; `NotifyError` on failure | network |
| `cli.py` | argv, environment | exit code; prints | everything above |

Bazarr calls (checked against Bazarr 1.6.2):

- `GET /api/episodes/wanted`, `GET /api/movies/wanted`: `{"data": [...], "total": n}`. Episode rows carry `seriesTitle`,
  `episode_number` (`"2x5"`), `sonarrSeriesId`, `sonarrEpisodeId`, `missing_subtitles`; movie rows carry `title`,
  `radarrId`, `missing_subtitles`. Each missing entry has `code2`, `hi`, `forced`.
- The search, the same call as the search button next to each missing language on Bazarr's Wanted page:
  `PATCH /api/episodes/subtitles?seriesid=&episodeid=` or `PATCH /api/movies/subtitles?radarrid=`, with a form body
  `language=<code2>&hi=true|false&forced=true|false`. Bazarr answers `204` at once and runs the search as a job in its
  own queue (Bazarr's System > Jobs). It searches the providers set up in Bazarr; it cannot add providers.
- `GET /api/system/ping` (no key) and `GET /api/system/status` (needs the key) for `doctor`. Every call sends `X-API-KEY`.

## The state file

`LOMBO_SUBS_STATE_FILE` (default `/data/state.json`), written only by `run`:

```json
{"titles": {"movie:21": {"title": "Example Movie", "first_seen": 1800000000.0,
                         "reported": true, "last_search": 1800600000.0}}}
```

Bazarr's wanted lists carry no date, so `first_seen` is the first time this app saw the title in a list; the days
count from there. A title Bazarr stops listing (it got its subtitles, or was removed) is dropped, and if it comes back
its clock starts again. If Bazarr cannot be read, the round stops before the state is touched, so an outage never
resets a clock. A missing or damaged file means "start fresh".

## What each command prints

- `doctor`: one line per check (`[ ok ]` or `[FAIL]`): Bazarr reachable (and its version), API key accepted, the state
  folder writable, the languages, the webhook, the mode. Exit 1 on any `[FAIL]`.
- `plan`: one line per overdue title, oldest first: `<detail> (<code2>[, ...]) missing for <n> d[ -> search]`, then a
  count line. `-> search` marks the ones a live `run` would search now. Changes nothing, writes nothing, sends nothing.
  Titles Bazarr lists that no `run` has tracked yet are only counted (their clock starts with the next `run`).
- `run`: the same lines, then `searched: <detail>` for each search asked of Bazarr (or `would search:` in dry run), and
  a line saying whether an alert went out. Exit 1 when Bazarr cannot be read.
- A bad setting exits 2 with a line naming the variable. Bazarr down or the key refused: a `[FAIL]` line, nothing changed.

## Safe by default

- `DRY_RUN` is true until the person sets it to false. In dry run `run` keeps the clocks but sends no alert and asks for no search.
- `plan` never changes anything and never alerts.
- At most `MAX_SEARCHES_PER_RUN` searches a round, and a title is searched again only after `SEARCH_COOLDOWN_HOURS`.
- Each title is reported once; it is reported again only if it disappears from Bazarr's list and comes back.
- A failed read of either wanted list skips the whole round: no state change, no alert, no search.
- In `--loop` mode one failed round is printed and the next one still runs.

## Settings

Every setting is an environment variable with the `LOMBO_SUBS_` prefix, validated in `config.py`; the list with
defaults is in [`.env.example`](../.env.example). To add one: read it in `config.py` with a clear error, add a line to
`.env.example`, and add a test.

## Adding a Bazarr call

Add a method to `Bazarr` in `bazarr.py`, the path to the fake in `tests/conftest.py`, and a test. Bazarr's own API
reference is at `http://your-bazarr:6767/api/swagger.json`. Check a new call against a throwaway Bazarr before relying on it.
