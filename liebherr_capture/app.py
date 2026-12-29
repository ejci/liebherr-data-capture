"""The polling loop. Appliances are read one after another."""
import logging
import signal
import threading
import time

from .api import ApiError, Client
from .influx import DryRunWriter, InfluxWriter, build_points, status_point
from .points import named, rows

log = logging.getLogger("liebherr_capture")

DEVICE_REFRESH_S = 900
# These concern the key, not one appliance, so asking on would not help.
STOP_STATUSES = (401, 403, 429)


def backoff(err: ApiError, interval: float) -> float:
    if err.status == 429:
        return max(err.retry_after or 0, interval * 5)
    if err.status in (401, 403):
        return max(600, interval)
    return interval


class Collector:
    def __init__(self, client, writer, interval, clock=time.monotonic):
        self._client, self._writer, self._interval = client, writer, interval
        self._clock = clock
        self._devices, self._listed_at = [], None
        self._errors = {}

    def _failed(self, context: str, err: Exception) -> None:
        """Failures are recorded once, not on every poll while they last."""
        message = str(err) if isinstance(err, ApiError) else f"{type(err).__name__}: {err}"
        if self._errors.get(context) != message:
            log.warning("request failed", extra={"ctx": {"context": context, "err": message}})
            self._writer.error(context, message)
        self._errors[context] = message

    def _refresh(self) -> None:
        now = self._clock()
        if self._listed_at is not None and now - self._listed_at < DEVICE_REFRESH_S:
            return
        devices = named(self._client.devices())
        if devices != self._devices:
            log.info("appliances", extra={"ctx": {"devices": [d[0] for d in devices]}})
        if not devices:
            log.warning("the account lists no connected appliances")
        else:
            self._listed_at = now
        self._devices = devices
        self._errors.pop("list devices", None)

    def poll(self) -> float:
        """One round. Returns the seconds to wait before the next one."""
        try:
            self._refresh()
        except Exception as err:
            self._failed("list devices", err)
            if isinstance(err, ApiError) and err.status in STOP_STATUSES:
                return backoff(err, self._interval)
        for name, kind, device_id, model in self._devices:
            context = f"poll {name}"
            try:
                points = build_points(
                    name, kind, model, rows(self._client.controls(device_id), kind)
                )
                reachable = True
            except Exception as err:
                self._failed(context, err)
                if isinstance(err, ApiError) and err.status in STOP_STATUSES:
                    return backoff(err, self._interval)
                points, reachable = [], False
            else:
                self._errors.pop(context, None)
            points.append(status_point(name, kind, model, reachable))
            try:
                self._writer.write(points)
            except Exception as err:
                log.error("InfluxDB write failed", extra={"ctx": {"device": name, "err": str(err)}})
                continue
            if reachable:
                log.info("data pushed", extra={"ctx": {"device": name, "points": len(points)}})
        return self._interval


def run(config) -> int:
    writer = DryRunWriter() if config.dry_run else InfluxWriter(config)
    if not writer.check():
        log.error("InfluxDB is not reachable", extra={"ctx": {"url": config.influx_url}})
        return 1
    stop = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    collector = Collector(Client(config.api_key), writer, config.poll_interval_s)
    log.info("starting")
    while not stop.is_set():
        stop.wait(collector.poll())
    log.info("stopping")
    writer.close()
    return 0
