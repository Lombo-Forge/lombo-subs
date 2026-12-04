# How it works

## Contents

- [The round](#the-round)
- [Which titles count](#which-titles-count)
- [The clock](#the-clock)
- [Reports](#reports)
- [Searches](#searches)
- [When Bazarr cannot be read](#when-bazarr-cannot-be-read)

## The round

Each round (`plan`, `run`, or every `LOMBO_SUBS_INTERVAL_SECONDS` with `run --loop`, 6 hours by default):

1. Read Bazarr's two wanted lists: episodes and movies missing subtitles.
2. Keep the rows missing one of `LOMBO_SUBS_LANGUAGES`.
3. `run` only: update the state file (new titles start their clock, gone ones are forgotten).
4. List the titles missing for more than `LOMBO_SUBS_MIN_DAYS`, oldest first.
5. `run` with `DRY_RUN=false` only: ask Bazarr to search for the ones due, then send one alert listing the ones not
   reported before.

## Which titles count

A row counts when its missing languages include one of yours. Hearing-impaired and forced subtitles count as their
language (`en:hi` is still `en`). Episodes are shown as `Show S02E05` (Bazarr sends `2x5`); a row with an episode number
in another shape keeps just the show's name. A row without the ids a search needs is skipped.

A language that is not in one of Bazarr's language profiles is never listed as missing by Bazarr, so this app cannot see it either.

## The clock

Bazarr's lists say what is missing, not since when. The first time a title is seen, `run` writes the time into the state
file; the days count from then. A title is overdue when it has been listed for **more than** `MIN_DAYS` (exactly 7 days
is not yet). When Bazarr stops listing a title (it got its subtitles, or it was removed), it is forgotten; if it comes
back, its clock starts over. Deleting the state file is safe: every clock just starts again.

`plan` reads the state but never writes it, so titles no `run` has seen yet are only counted.

## Reports

One alert per round, listing the titles that became overdue since the last alert. Each title is reported once. The
message is capped at 20 lines and under 2000 characters (Discord's limit); the rest is a count. If the webhook fails,
the titles stay unreported and go out with the next round. Without a webhook, they are printed and marked reported.

## Searches

For each overdue title (oldest first) whose last search is older than `SEARCH_COOLDOWN_HOURS`, at most
`MAX_SEARCHES_PER_RUN` per round, the app makes the same call as the search button next to each missing language on
Bazarr's Wanted page: one per missing language of yours. Bazarr answers at once and runs the search in its own job queue
(System > Jobs), with the providers set up in Bazarr. A title stays listed until Bazarr finds something, and is searched
again after the cooldown.

## When Bazarr cannot be read

If either wanted list cannot be read (Bazarr down, the key refused, an answer that is not the expected shape), the
round stops with a `[FAIL]` line that says nothing was changed: no state update, no alert, no search. The clocks survive
the outage. In `--loop` mode the next round runs as usual.
