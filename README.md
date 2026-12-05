<p align="center"><img src="assets/banner.svg" alt="LomboSubs" width="100%"></p>

<p align="center">
  <a href="LICENSE"><img alt="License: GPL-3.0" src="https://img.shields.io/github/license/Lombo-Forge/lombo-subs"></a>
  <a href="https://github.com/Lombo-Forge/lombo-subs/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/Lombo-Forge/lombo-subs/ci.yml?branch=main&label=CI"></a>
  <a href="https://github.com/Lombo-Forge/lombo-subs/actions/workflows/codeql.yml"><img alt="CodeQL" src="https://img.shields.io/github/actions/workflow/status/Lombo-Forge/lombo-subs/codeql.yml?branch=main&label=CodeQL"></a>
  <a href="https://github.com/Lombo-Forge/lombo-subs/releases"><img alt="Release" src="https://img.shields.io/github/v/release/Lombo-Forge/lombo-subs?include_prereleases"></a>
  <img alt="Python 3.12+" src="https://img.shields.io/badge/python-3.12%2B-blue">
  <a href="https://ko-fi.com/datlombardo"><img alt="Support on Ko-fi" src="https://img.shields.io/badge/Ko--fi-support-FF5E5B?logo=ko-fi&logoColor=white"></a>
</p>

# LomboSubs

Finds the movies and episodes that Bazarr has had no subtitles for in your languages for more than a week, tells you
about them through a webhook, and asks Bazarr to search again for them, a few at a time.

```text
$ lombo-subs plan
Example Movie (en) missing for 12 d -> search
Example Show S02E05 (en:hi) missing for 9 d -> search
2 title(s) missing en subtitles for more than 7 d
```

## Contents

- [Install in a minute](#install-in-a-minute)
- [Commands](#commands)
- [Settings](#settings)
- [What stays the same in 1.x](#what-stays-the-same-in-1x)
- [What is not verified](#what-is-not-verified)
- [FAQ](#faq)
- [Go further](#go-further)
- [Contributing and licence](#contributing-and-licence)

## Install in a minute

1. In Bazarr, open Settings > General > Security and copy the API key.
2. Copy `.env.example` to `.env` and fill in Bazarr's URL and the key.
3. Start it:
   ```sh
   mkdir data && sudo chown 999 data
   docker compose -f compose.example.yaml up -d
   docker compose -f compose.example.yaml exec lombo-subs lombo-subs doctor
   ```

It starts in dry-run mode: it keeps its clocks but sends nothing and searches nothing. After a week, `lombo-subs plan`
shows what it would report and search; set `LOMBO_SUBS_DRY_RUN=false` when you are happy.

**Building it into your own dashboard** (a card listing what is still missing): follow
[docs/integrate.md](docs/integrate.md). It is written so a coding agent can follow it and fit it to your project.

## Commands

| Command | What it does |
|---|---|
| `lombo-subs doctor` | Checks your settings, that Bazarr answers and accepts the key, and that the state folder is writable. Exit code 1 if anything fails. |
| `lombo-subs plan` | Lists the titles missing subtitles for too long, oldest first; `-> search` marks the ones a live run would search now. Never changes or writes anything. |
| `lombo-subs run [--loop]` | Starts the clocks for new titles, then (only when `DRY_RUN=false`) reports newly overdue titles and asks Bazarr to search. `--loop` repeats every `LOMBO_SUBS_INTERVAL_SECONDS` (6 hours). |

How it decides, and what it remembers: [docs/how-it-works.md](docs/how-it-works.md).

## Settings

Everything is an environment variable, listed with defaults in [.env.example](.env.example).

| Setting | Default | What it does |
|---|---|---|
| `LOMBO_SUBS_BAZARR_URL`, `LOMBO_SUBS_BAZARR_API_KEY` | none | Where Bazarr answers, and its key. Required. |
| `LOMBO_SUBS_LANGUAGES` | `en` | The languages you care about, as two-letter codes (`en,fr`). |
| `LOMBO_SUBS_MIN_DAYS` | `7` | A title is reported after Bazarr has listed it as missing for more than this many days. |
| `LOMBO_SUBS_MAX_SEARCHES_PER_RUN` | `10` | Searches per round, at most. `0` = report only. |
| `LOMBO_SUBS_SEARCH_COOLDOWN_HOURS` | `72` | The same title is searched again at most this often. |
| `LOMBO_SUBS_STATE_FILE` | `/data/state.json` | Where it remembers when each title was first seen. |
| `LOMBO_SUBS_WEBHOOK_URL` | empty | Any JSON webhook (Discord, Slack, or a bridge). Empty means no alerts. |
| `LOMBO_SUBS_DRY_RUN` | `true` | `true` = no alerts and no searches. |
| `LOMBO_SUBS_INTERVAL_SECONDS` | `21600` | Seconds between rounds with `--loop`. |

## What stays the same in 1.x

The command names and their options, the `LOMBO_SUBS_*` setting names and what they mean, and the state file in [docs/architecture.md](docs/architecture.md#the-state-file) will not change in 1.x. New commands, settings and fields can be added, and a new setting has a default that
keeps the old behaviour. Something that has to go is named in the release notes of the release before it is removed.
It never deletes or replaces a subtitle: it only asks Bazarr to search, within the cap and the cooldown.

## What is not verified

- **It was checked against Bazarr 1.6.2 only**, in a throwaway container whose wanted lists were filled in by hand
  (no Sonarr or Radarr behind it). The wanted lists, the key check and the search call were confirmed there: the
  search is the same call Bazarr's own Wanted page makes, and Bazarr ran it as a job. No provider was set up, so no
  subtitle was actually downloaded. Other Bazarr versions may differ.
- Webhook delivery was tested only against a fake receiver, not Discord or Slack.

## FAQ

**Is it safe to try?** Yes. Dry run is the default: no alerts, no searches, and `plan` never changes anything.

**Why does it wait a week?** Bazarr's lists carry no date, so the app counts from the first time it saw a title. A
title that gets its subtitles in the first days was never a problem.

**Will it hammer my subtitle providers?** No. At most `MAX_SEARCHES_PER_RUN` titles a round, each at most once per
`SEARCH_COOLDOWN_HOURS`. Bazarr's own scheduled search keeps running as before.

**Will it repeat the same alert?** No. Each title is reported once. If it gets its subtitles and later goes missing
again, its clock starts over.

**Can I get ntfy, Gotify or email?** Point the webhook at a bridge such as Apprise. The message is JSON with the text
under `content` and `text`.

## Go further

The quick start above is the whole app; nothing here is needed to use it. When you want more:

- **Tune it:** every setting is in [Settings](#settings) and [.env.example](.env.example).
- **Build it into your own dashboard:** [docs/integrate.md](docs/integrate.md): a card listing what is still missing, and for how long.
- **Change what it does:** open this repository in a coding agent and ask for the change; its `adapt` skill
  (`.claude/skills/adapt/`) keeps the safety checks in place. How the code is laid out: [docs/architecture.md](docs/architecture.md).
- **Wire it into a whole server**, next to the other Lombo-Forge apps, the way the author's is:
  [the map](https://github.com/Lombo-Forge/lombo/blob/main/docs/integrate.md).

## Contributing and licence

Contribution, security and conduct rules come from the [Lombo-Forge organisation](https://github.com/Lombo-Forge/.github). Licensed under [GPL-3.0](LICENSE). Credits are in [NOTICE.md](NOTICE.md). Not affiliated with or endorsed by the Bazarr or Jellyfin projects.
