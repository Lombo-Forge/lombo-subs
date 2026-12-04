---
name: adapt
description: Change LomboSubs's rules, thresholds, settings or alerts without breaking it. Use when the user wants different behaviour, a new setting, a new Bazarr call or a different alert target.
---

# Adapt LomboSubs

1. **Change a rule:** edit `pick()`, `track()` or `decide()` in `core.py`. Write the test first in `tests/test_core.py`
   with plain data, watch it fail, then change the code. Keep `core.py` free of network, disk and clock; pass what it
   needs in. Update the contracts in `docs/architecture.md` in the same change.
2. **Add a setting:** read and validate it in `config.py` (the error must name the variable), add a commented line to
   `.env.example`, and add a bad-value case in `tests/test_app.py`.
3. **Add a Bazarr call:** add a method to `bazarr.py`, the path to the fake in `tests/conftest.py`, and a test. Bazarr's
   API reference is at `/api/swagger.json`. Confirm the call against a throwaway Bazarr before relying on it. Calls that
   change things run only in `run`, only when `DRY_RUN=false`.
4. **Change alerts:** `notify.py` posts JSON (`content` and `text`) to a webhook; `core.message()` builds the text and
   keeps it under the 2000 characters Discord accepts.
5. **Run:** `pre-commit run --all-files`, `pytest -q --cov`, `sh scripts/leak-check.sh`. All must pass.
6. **Stay safe:** `DRY_RUN` must still default to true, `plan` must stay read-only, a failed read of Bazarr must still
   skip the whole round, and searches must stay capped.
