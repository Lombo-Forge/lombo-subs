# Troubleshooting

## Contents

- [Start with doctor](#start-with-doctor)
- [Doctor lines](#doctor-lines)
- [Nothing is listed](#nothing-is-listed)
- [Alerts do not arrive](#alerts-do-not-arrive)
- [Searches find nothing](#searches-find-nothing)

## Start with doctor

`lombo-subs doctor` checks the settings, Bazarr and the state folder, one line each. Remove hostnames, addresses and
keys before sharing the output.

## Doctor lines

| Line | Meaning and fix |
|---|---|
| `[FAIL] settings: LOMBO_SUBS_...` | A setting is missing or invalid; the message names it. |
| `Bazarr reachable: ... <urlopen error>` | Wrong URL, or Bazarr is down. From the container, `http://bazarr:6767` needs a shared network. |
| `API key accepted: ... HTTP 401 (API key refused)` | Wrong key. Copy it from Bazarr: Settings > General > Security. |
| `... not JSON (is this Bazarr's address?)` | Something else answers at that URL (a login page, a proxy). Use Bazarr's own address. |
| `state file writable: cannot write ...` | Mount a folder at `/data` writable by uid 999, or change `LOMBO_SUBS_STATE_FILE`. |

A round that prints `[FAIL] ... nothing was changed this round` could not read the wanted lists. That is on purpose: an
outage never resets a clock or sends a half report.

## Nothing is listed

- The clocks start with the first `run`, and a title is listed only after more than `LOMBO_SUBS_MIN_DAYS`. `plan` says
  how many titles are "not tracked yet".
- The state file must survive restarts: mount `/data`. Without it every restart starts the clocks again.
- Check Bazarr's own Wanted page. If a title is not there, Bazarr does not consider it missing (no language profile, or
  the language is not in it).
- `LOMBO_SUBS_LANGUAGES` uses two-letter codes (`en`, not `eng` or `English`).

## Alerts do not arrive

- `DRY_RUN=true` sends nothing. `run` says `(dry run: ...)` in that case.
- No webhook set: `run` prints `not sent: no webhook set`.
- Each title is reported once. Deleting the state file makes everything new again, after `MIN_DAYS`.

## Searches find nothing

The search runs inside Bazarr (System > Jobs shows it). If nothing is found, Bazarr's providers have nothing for that
release; check Bazarr's log and providers. Raising the search rate does not help and uses up provider quotas.
