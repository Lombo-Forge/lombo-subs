# Setup

## Contents

- [What you need](#what-you-need)
- [Steps](#steps)
- [Choosing how much it searches](#choosing-how-much-it-searches)
- [Webhooks](#webhooks)
- [Running without Docker](#running-without-docker)

## What you need

- Bazarr (checked with 1.6.2) connected to Sonarr and/or Radarr, with language profiles for the languages you want.
- Bazarr's API key: Settings > General > Security.
- Optional: a webhook URL (Discord, Slack, or a bridge such as Apprise for ntfy, Gotify or email).

LomboSubs only needs to reach Bazarr over HTTP. Put it on the same Docker network (see `compose.example.yaml`).

## Steps

1. Copy `.env.example` to `.env` and fill in `LOMBO_SUBS_BAZARR_URL` and `LOMBO_SUBS_BAZARR_API_KEY`.
2. Make the data folder writable by the container user: `mkdir data && sudo chown 999 data`.
3. `docker compose -f compose.example.yaml up -d`. The first round starts the clocks.
4. `docker compose -f compose.example.yaml exec lombo-subs lombo-subs doctor` and fix every `[FAIL]`.
5. After `LOMBO_SUBS_MIN_DAYS`, `... exec lombo-subs lombo-subs plan` shows what it would report and search.
6. Set `LOMBO_SUBS_DRY_RUN=false` and restart to start alerts and searches.

## Choosing how much it searches

Every search uses your Bazarr providers' daily quotas. The defaults (10 titles a round, every 6 hours, each title at
most every 72 hours) stay small. For report only, set `LOMBO_SUBS_MAX_SEARCHES_PER_RUN=0`.

## Webhooks

The alert is a JSON POST with the text under `content` (Discord) and `text` (Slack and compatible). For anything else,
point it at a bridge.

## Running without Docker

```sh
pip install .
export LOMBO_SUBS_BAZARR_URL=http://localhost:6767 LOMBO_SUBS_BAZARR_API_KEY=... LOMBO_SUBS_STATE_FILE=./state.json
lombo-subs doctor
lombo-subs run --loop
```
