"""Settings, read once from environment variables (see .env.example).

Every setting has a LOMBO_SUBS_ prefix so it never collides with another container's variables.
A bad value stops the app at start-up with a message that names the variable.
"""

import re
from dataclasses import dataclass
from urllib.parse import urlparse

PREFIX = "LOMBO_SUBS_"


class ConfigError(Exception):
    """A setting is missing or invalid. The message says which one and what to do."""


@dataclass(frozen=True)
class Config:
    bazarr_url: str
    bazarr_api_key: str
    languages: tuple[str, ...]
    min_days: int
    max_searches: int
    cooldown_hours: int
    state_file: str
    webhook_url: str | None
    dry_run: bool
    interval_seconds: int


def _truthy(value: str, name: str) -> bool:
    """Strict on/off: a typo such as DRY_RUN=treu is an error, never a silent 'off'."""
    word = value.strip().lower()
    if word in {"1", "true", "yes", "on"}:
        return True
    if word in {"0", "false", "no", "off"}:
        return False
    raise ConfigError(f"{PREFIX}{name} must be true or false (got {value!r})")


def from_env(env: dict[str, str]) -> Config:
    def get(name: str, default: str = "") -> str:
        return (env.get(PREFIX + name) or default).strip()

    def number(name: str, default: int, low: int, unit: str) -> int:
        try:
            n = int(get(name, str(default)))
        except ValueError:
            raise ConfigError(f"{PREFIX}{name} must be a whole number of {unit}") from None
        if n < low:
            raise ConfigError(f"{PREFIX}{name} must be at least {low}")
        return n

    url = get("BAZARR_URL").rstrip("/")
    if urlparse(url).scheme not in {"http", "https"} or not urlparse(url).netloc:
        raise ConfigError(f"{PREFIX}BAZARR_URL must be a full URL such as http://bazarr:6767 (got {url!r})")

    key = get("BAZARR_API_KEY")
    if not key or key == "changeme":
        raise ConfigError(f"{PREFIX}BAZARR_API_KEY is not set. Find it in Bazarr: Settings > General > Security.")

    languages = tuple(dict.fromkeys(c.strip().lower() for c in get("LANGUAGES", "en").split(",") if c.strip()))
    if not languages or not all(re.fullmatch(r"[a-z]{2}", c) for c in languages):
        raise ConfigError(f"{PREFIX}LANGUAGES must be two-letter codes separated by commas, such as en or en,fr")

    webhook = get("WEBHOOK_URL") or None
    if webhook and urlparse(webhook).scheme not in {"http", "https"}:
        raise ConfigError(f"{PREFIX}WEBHOOK_URL must start with http:// or https:// (or be empty)")

    return Config(
        bazarr_url=url,
        bazarr_api_key=key,
        languages=languages,
        min_days=number("MIN_DAYS", 7, 0, "days"),
        max_searches=number("MAX_SEARCHES_PER_RUN", 10, 0, "searches"),
        cooldown_hours=number("SEARCH_COOLDOWN_HOURS", 72, 1, "hours"),
        state_file=get("STATE_FILE", "/data/state.json"),
        webhook_url=webhook,
        # Safe by default: nothing changes anything until the person sets DRY_RUN=false.
        dry_run=_truthy(get("DRY_RUN", "true"), "DRY_RUN"),
        interval_seconds=number("INTERVAL_SECONDS", 21600, 60, "seconds"),
    )
