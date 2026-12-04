# Security notes

## Contents

- [What it can change](#what-it-can-change)
- [What it holds](#what-it-holds)
- [The files it writes](#the-files-it-writes)

## What it can change

Only one thing, and only with `LOMBO_SUBS_DRY_RUN=false`: it asks Bazarr to search for subtitles for a title, the same
call as the search button on Bazarr's Wanted page. It never deletes or uploads subtitles, never changes Bazarr's
settings, and never touches media files. It opens no port.

## What it holds

- Bazarr's API key, which can do anything in Bazarr. Keep it in `.env` (git-ignored); it is sent only to
  `LOMBO_SUBS_BAZARR_URL`, in the `X-API-KEY` header, and never printed.
- The webhook URL, which lets anyone post to that channel. It is never printed.

Use `https://` for both when they cross a network you do not trust.

## The files it writes

One JSON file, `LOMBO_SUBS_STATE_FILE`: title names, keys such as `movie:21`, and times. It is replaced atomically, and a
damaged file is treated as empty. The container runs as uid 999 with a read-only root file system.
