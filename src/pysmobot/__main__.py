"""CLI for dogfooding pysmobot during a real cook. Never sends a set point.

    python -m pysmobot status --host 192.168.1.130
    python -m pysmobot watch --host 192.168.1.130 --interval 5 --csv out.csv
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import aiohttp

from .client import SmobotClient
from .exceptions import SmobotConnectionError, SmobotResponseError
from .models import SmobotStatus

# Same columns as phase0/smobot_logger.py, so `watch --csv` output is a drop-in
# replacement for that script's logs.
_KNOWN_FIELDS = (
    "time",
    "grl",
    "fd1",
    "fd2",
    "err",
    "p",
    "i",
    "d",
    "dpr",
    "ld",
    "set",
    "ds",
    "sot",
    "kp",
    "ki",
    "kd",
    "flg",
)
_CSV_COLUMNS = (
    ["ts_utc", "ok", "latency_ms", "consecutive_failures", "error"]
    + list(_KNOWN_FIELDS)
    + ["extra_fields", "raw"]
)


def _print_status(status: SmobotStatus) -> None:
    def shown(value: object, suffix: str = "") -> str:
        return "--" if value is None else f"{value}{suffix}"

    print(f"grill    {shown(status.grill_f, '°F'):>8}   setpoint {status.setpoint_f}°F")
    print(f"food 1   {shown(status.food1_f, '°F'):>8}")
    print(f"food 2   {shown(status.food2_f, '°F'):>8}")
    print(
        f"damper   {shown(status.damper_pct, '%'):>7}   "
        f"controlling: {status.controlling}   lid open: {status.lid_open}"
    )
    print(
        f"pid      err={shown(status.pid_error)} p={shown(status.pid_p)} "
        f"i={shown(status.pid_i)} d={shown(status.pid_d)} "
        f"(kp={status.kp} ki={status.ki} kd={status.kd})"
    )
    print(f"timer    {status.timer}   damper fault: {status.damper_fault}")


async def _run_status(host: str, timeout: float) -> int:
    async with aiohttp.ClientSession() as session:
        async with SmobotClient(host, session=session, timeout=timeout) as client:
            try:
                status = await client.get_status()
            except (SmobotConnectionError, SmobotResponseError) as exc:
                print(f"error: {exc}", file=sys.stderr)
                return 1
    _print_status(status)
    return 0


async def _run_watch(host: str, timeout: float, interval: float, csv_path: Path) -> int:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not csv_path.exists()
    failures = 0

    print(f"Logging {host} every {interval:g}s -> {csv_path}  (Ctrl-C to stop)")

    async with (
        aiohttp.ClientSession() as session,
        SmobotClient(host, session=session, timeout=timeout) as client,
    ):
        with csv_path.open("a", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=_CSV_COLUMNS)
            if new_file:
                writer.writeheader()
            try:
                while True:
                    row: dict[str, object] = {
                        "ts_utc": datetime.now(UTC).isoformat(timespec="seconds")
                    }
                    start = time.monotonic()
                    try:
                        status = await client.get_status()
                    except (SmobotConnectionError, SmobotResponseError) as exc:
                        failures += 1
                        row.update(ok=0, consecutive_failures=failures, error=str(exc))
                        line = f"FAIL #{failures}: {exc}"
                    else:
                        failures = 0
                        latency_ms = round((time.monotonic() - start) * 1000)
                        raw = status.raw
                        row.update(
                            ok=1,
                            latency_ms=latency_ms,
                            consecutive_failures=0,
                            raw=json.dumps(raw),
                        )
                        for key in _KNOWN_FIELDS:
                            row[key] = raw.get(key, "")
                        extra = {k: v for k, v in raw.items() if k not in _KNOWN_FIELDS}
                        row["extra_fields"] = json.dumps(extra) if extra else ""
                        line = (
                            f"grill {status.grill_f}  set {status.setpoint_f}  "
                            f"fd1 {status.food1_f}  fd2 {status.food2_f}  "
                            f"dpr {status.damper_pct}  flg {status.flg}  "
                            f"lid_open {status.lid_open}  {latency_ms}ms"
                        )
                    writer.writerow(row)
                    f.flush()
                    print(f"{datetime.now():%H:%M:%S}  {line}", flush=True)
                    await asyncio.sleep(interval)
            except KeyboardInterrupt:
                print("\nStopped.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pysmobot", description="Smobot local API CLI")
    parser.add_argument("--host", required=True, help="Smobot IP/hostname on your LAN")
    parser.add_argument("--timeout", type=float, default=6.0, help="HTTP timeout in seconds")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="fetch and print one status reading")

    watch = sub.add_parser("watch", help="poll continuously and log to CSV")
    watch.add_argument("--interval", type=float, default=15.0, help="seconds between polls")
    watch.add_argument("--csv", required=True, type=Path, help="CSV file to append readings to")

    args = parser.parse_args(argv)

    if args.command == "status":
        return asyncio.run(_run_status(args.host, args.timeout))
    return asyncio.run(_run_watch(args.host, args.timeout, args.interval, args.csv))


if __name__ == "__main__":
    sys.exit(main())
