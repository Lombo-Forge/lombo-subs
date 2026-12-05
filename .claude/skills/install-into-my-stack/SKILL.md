---
name: install-into-my-stack
description: Help a user install LomboSubs next to their own Bazarr and verify it with doctor. Use when someone asks to set it up, install it, or add it to their compose file or server.
---

# Install LomboSubs into the user's setup

Ask one question at a time and use the answers; never assume a layout.

1. **How do you run Bazarr?** Docker compose (add the `lombo-subs` service from `compose.example.yaml` and join
   Bazarr's network, so the URL can be `http://bazarr:6767`), another compose project (join its network), or on
   the LAN (use the machine's address).
2. **The API key:** Bazarr, Settings > General > Security > API Key. Never print or commit it.
3. **Which subtitle languages matter to them?** Two-letter codes for `LOMBO_SUBS_LANGUAGES` (default `en`). They must be
   in a Bazarr language profile, or Bazarr never lists them as missing.
4. **Write `.env`** from `.env.example` (git-ignored). Keep `LOMBO_SUBS_DRY_RUN=true`. Create the data folder and make it
   writable by uid 999 (`mkdir data && sudo chown 999 data`).
5. **Run `lombo-subs doctor`**, fix every `[FAIL]` (see `troubleshoot`), then `lombo-subs run` once so the clocks start,
   and `lombo-subs plan` to walk through what it lists.
6. **Alerts and searches:** ask for a webhook (Discord, Slack, or a bridge). Explain that every search uses their
   Bazarr providers' quotas; pick `MAX_SEARCHES_PER_RUN` with them (0 = report only). Only then set `DRY_RUN=false`.
7. **More than the basic install?** If they want the list in their own dashboard, follow `docs/integrate.md` step by
   step and fit it to their project (their web framework, their compose file); end with its "Check that it works" list.
   If they had a list of their own before, seed the state file with its dates as that page says, before the first round.

Say plainly that it was checked against Bazarr 1.6.2 only; `doctor` checks the basics.
