# Build LomboSubs into your own dashboard

The basic install ([README](../README.md#install-in-a-minute)) is enough for alerts and searches. This page is for
more: a card in your own admin page listing the titles still missing subtitles and for how long. It is written so a
person or a coding agent can follow it step by step and fit it to an existing project.

LomboSubs stays the only thing that talks to Bazarr. Your dashboard only reads one JSON file.

## Contents

- [Set up](#set-up)
- [Show the list](#show-the-list)
- [Check that it works](#check-that-it-works)
- [How the author's server does it](#how-the-authors-server-does-it)

## Set up

1. Keep the state file in LomboSubs' data folder (the default, `LOMBO_SUBS_STATE_FILE=/data/state.json`).
2. Mount that folder into your dashboard's container, read-only:
   ```yaml
   services:
     my-dashboard:
       volumes:
         - ./lombo-subs-data:/subs:ro     # the folder LomboSubs has as /data
   ```
3. The file appears after the first round (`lombo-subs run`, or within `INTERVAL_SECONDS` of starting `run --loop`).
   In dry run it is written too.

## Show the list

The file is described in [architecture.md](architecture.md#the-state-file):
`{"titles": {"<kind>:<id>": {"title", "first_seen", ...}}}`, with `first_seen` in Unix seconds.

Rules for your reader:

- Days missing = now minus `first_seen`. Show a title only after `LOMBO_SUBS_MIN_DAYS` (7 by default), the same rule
  the alerts use, or the list fills with titles Bazarr is still about to find.
- The key's prefix is `movie:` or `episode:`; `title` is ready to show ("Example Show S02E05").
- The file's modification time is when Bazarr was last read. LomboSubs leaves the file untouched when Bazarr cannot be
  read, so a file older than about two `INTERVAL_SECONDS` (13 hours with the default 6) means "Bazarr has not been
  read lately"; say so on the card.
- A missing file means "not checked yet"; a damaged one, "cannot be read". Never fail your page over it.
- Ignore keys you do not know: new fields can be added in 1.x.

A reader in Python, the whole of it:

```python
import json
import os
import time


def missing_subs(path="/subs/state.json", min_days=7):
    try:
        age = time.time() - os.path.getmtime(path)
        with open(path, encoding="utf-8") as f:
            titles = json.load(f)["titles"]
    except FileNotFoundError:
        return {"status": "not checked yet", "rows": []}
    except (OSError, ValueError, KeyError, TypeError):
        return {"status": "cannot be read", "rows": []}
    rows = []
    for key, t in titles.items():
        days = (time.time() - float(t["first_seen"])) / 86400
        if days > min_days:
            rows.append({"kind": key.split(":")[0], "title": str(t.get("title") or key), "days": int(days)})
    rows.sort(key=lambda r: -r["days"])
    return {"status": "stale" if age > 13 * 3600 else "ok", "rows": rows}
```

## Check that it works

1. `docker compose exec lombo-subs lombo-subs doctor`: every line `ok`.
2. `lombo-subs plan` lists the same titles (older than `MIN_DAYS`) as your card.
3. Stop Bazarr for longer than two intervals: the card says the list is old; start it again and it clears.

## How the author's server does it

The author's server has a small Python web panel (FastAPI) next to the apps:

- LomboSubs' data folder is mounted into the panel as `/subs`, read-only.
- The panel's Library tab has a "Missing subtitles" card built from the reader above: the oldest titles first with
  their days, and a line when the list is more than 13 hours old ("LomboSubs hasn't read Bazarr lately").
- Before LomboSubs, the panel kept its own list in its database. When switching, it seeded LomboSubs' state file from
  that list (key, title, first-seen time), so no clock restarted. If you have such a history, do the same before the
  first round: write `{"titles": {"<kind>:<id>": {"title": ..., "first_seen": ...}}}` with the old dates.
- Alerts go to an admin-only Discord channel; the card is for looking things up between alerts.
