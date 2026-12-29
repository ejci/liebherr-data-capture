"""Environment-variable configuration."""
import os
from dataclasses import dataclass

INFLUX_VARS = ("INFLUX_URL", "INFLUX_TOKEN", "INFLUX_ORG", "INFLUX_BUCKET")


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class Config:
    api_key: str
    poll_interval_s: float
    dry_run: bool
    influx_url: str = ""
    influx_token: str = ""
    influx_org: str = ""
    influx_bucket: str = ""


def load(env=None) -> Config:
    env = os.environ if env is None else env
    dry_run = env.get("LIEBHERR_DRY_RUN", "").lower() == "true"
    required = ("LIEBHERR_API_KEY",) + (() if dry_run else INFLUX_VARS)
    missing = [v for v in required if not env.get(v)]
    if missing:
        raise ConfigError(f"missing environment variables: {', '.join(missing)}")
    try:
        interval_ms = int(env.get("LIEBHERR_POLL_INTERVAL") or 60000)
    except ValueError:
        raise ConfigError("LIEBHERR_POLL_INTERVAL must be a number of milliseconds") from None
    # The cloud API limits the number of calls, without saying how many.
    if interval_ms < 30000:
        raise ConfigError("LIEBHERR_POLL_INTERVAL must be at least 30000 ms")
    return Config(
        api_key=env["LIEBHERR_API_KEY"],
        poll_interval_s=interval_ms / 1000,
        dry_run=dry_run,
        **{v.lower(): env.get(v, "") for v in INFLUX_VARS},
    )
