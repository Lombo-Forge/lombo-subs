"""Command line: doctor, plan, run. Talks to the outside world; core.py decides.

lombo-subs doctor        check the settings, Bazarr and the state folder; exit 1 on any failure
lombo-subs plan          list titles missing subtitles for too long; changes nothing, ever
lombo-subs run [--loop]  keep the clocks, report new ones and ask Bazarr to search (both only when
                         DRY_RUN=false); --loop repeats every INTERVAL_SECONDS
"""

import argparse
import os
import sys
import time
from collections.abc import Callable

from . import __version__, core, notify, state
from .bazarr import Bazarr, BazarrError
from .config import Config, ConfigError, from_env


def _rules(cfg: Config) -> core.Rules:
    return core.Rules(cfg.min_days, cfg.max_searches, cfg.cooldown_hours)


def _wanted(cfg: Config) -> dict[str, core.Wanted]:
    bz = Bazarr(cfg.bazarr_url, cfg.bazarr_api_key)
    try:
        return core.pick(bz.wanted_episodes(), bz.wanted_movies(), cfg.languages)
    except BazarrError as e:
        raise BazarrError(f"{e}. Could not read Bazarr's wanted lists; nothing was changed this round") from e


def doctor(cfg: Config) -> int:
    bz = Bazarr(cfg.bazarr_url, cfg.bazarr_api_key)
    ok = True

    def reachable() -> str:
        bz.ping()
        return cfg.bazarr_url

    def key_accepted() -> str:
        return f"yes (Bazarr {bz.status().get('bazarr_version', '?')})"

    def writable() -> str:
        state.save(cfg.state_file, state.load(cfg.state_file))
        return cfg.state_file

    checks: list[tuple[str, Callable[[], str]]] = [
        ("Bazarr reachable", reachable),
        ("API key accepted", key_accepted),
        ("state file writable", writable),
    ]
    for label, check in checks:
        try:
            print(f"[ ok ] {label}: {check()}")
        except (BazarrError, state.StateError) as e:
            print(f"[FAIL] {label}: {e}")
            ok = False
    print(f"[ ok ] languages: {', '.join(cfg.languages)}; reported after {cfg.min_days} d")
    print(f"[ ok ] webhook: {'set' if cfg.webhook_url else 'not set (alerts are skipped)'}")
    print(f"[ ok ] mode: {'dry run (nothing is sent or searched)' if cfg.dry_run else 'LIVE'}")
    return 0 if ok else 1


def _print(p: core.Plan, cfg: Config) -> None:
    for i in p.overdue:
        print(i)
    print(f"{len(p.overdue)} title(s) missing {', '.join(cfg.languages)} subtitles for more than {cfg.min_days} d")


def plan(cfg: Config, now: float) -> int:
    titles, wanted = state.load(cfg.state_file), _wanted(cfg)
    _print(core.decide(titles, wanted, now, _rules(cfg)), cfg)
    if new := len(wanted.keys() - titles.keys()):
        print(f"({new} more listed by Bazarr but not tracked yet: their clock starts with the next `run`)")
    return 0


def run_once(cfg: Config, now: float) -> int:
    wanted = _wanted(cfg)  # a failed read raises here, before the state is touched
    titles = core.track(state.load(cfg.state_file), wanted, now)
    p = core.decide(titles, wanted, now, _rules(cfg))
    _print(p, cfg)
    if cfg.dry_run:
        for i in p.search:
            print(f"would search: {i.wanted.detail}")
        print(f"(dry run: {len(p.report)} new title(s) not reported, nothing searched)")
        state.save(cfg.state_file, titles)
        return 0
    try:
        for i in p.search:
            Bazarr(cfg.bazarr_url, cfg.bazarr_api_key).search(i.wanted)
            titles[i.key]["last_search"] = now
            print(f"searched: {i.wanted.detail}")
        if p.report and cfg.webhook_url:
            notify.send(cfg.webhook_url, core.message(p.report))  # a failure leaves them unreported for next round
            print(f"alert sent: {len(p.report)} new title(s)")
        elif p.report:
            print(f"({len(p.report)} new title(s) not sent: no webhook set)")
        for i in p.report:
            titles[i.key]["reported"] = True
    finally:
        state.save(cfg.state_file, titles)  # keep the searches already asked for, even if a later call failed
    return 0


def main(argv: list[str] | None = None, env: dict[str, str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="lombo-subs", description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor")
    sub.add_parser("plan")
    run = sub.add_parser("run")
    run.add_argument("--loop", action="store_true")
    args = p.parse_args(argv)

    try:
        cfg = from_env(dict(os.environ) if env is None else env)
    except ConfigError as e:
        print(f"[FAIL] settings: {e}", file=sys.stderr)
        return 2

    if args.cmd == "doctor":
        return doctor(cfg)
    while True:
        try:
            if args.cmd == "plan":
                return plan(cfg, time.time())
            run_once(cfg, time.time())
        except (BazarrError, notify.NotifyError, state.StateError) as e:
            print(f"[FAIL] {e}", file=sys.stderr)  # a loop survives one bad round
            if not args.loop:
                return 1
        if not args.loop:
            return 0
        time.sleep(cfg.interval_seconds)


if __name__ == "__main__":
    sys.exit(main())
