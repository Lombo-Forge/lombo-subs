---
name: troubleshoot
description: Diagnose LomboSubs problems from doctor and plan output. Use when the app fails to start, doctor shows FAIL, nothing is reported, alerts do not arrive, or searches find nothing.
---

# Troubleshoot LomboSubs

Start with `lombo-subs doctor`; each line says what failed. The full table of lines and fixes is in
`docs/troubleshooting.md`; read it rather than guessing. Then `lombo-subs plan` lists every overdue title.

Rules of thumb:

- `plan` shows `0 title(s)` and "not tracked yet": nothing is wrong, the clocks start with the first `run`, and a title
  is listed only after more than `MIN_DAYS`. The state file (`LOMBO_SUBS_STATE_FILE`) holds them; it must be on a mounted folder.
- A `[FAIL]` reading Bazarr's wanted lists means the round changed nothing on purpose. Fix Bazarr or the key.
- `DRY_RUN=true` means no alerts and no searches. Check that first when "nothing happens".
- A search that finds nothing is Bazarr's providers having nothing: check Bazarr's System > Jobs and its log. This app
  cannot add providers.
- Never raise `MAX_SEARCHES_PER_RUN` or lower `SEARCH_COOLDOWN_HOURS` to "fix" a miss: it only burns provider quotas.
- When the user reports a bug, ask for `doctor` output with hostnames, addresses and keys removed.
