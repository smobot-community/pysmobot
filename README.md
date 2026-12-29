# pysmobot

Async, typed Python client for the [Smobot](https://www.mysmobot.com/) kamado smoker
controller's **local** API. Built for a Home Assistant integration; not affiliated with or
endorsed by IOT Controls LLC.

> **Unofficial and unsupported. Use at your own risk.** This talks to an unauthenticated local
> HTTP API that wasn't designed for third-party use. The Smobot's own controller and PID loop
> stay in charge of your fire at all times — this library only reads status and, if you choose
> to call it, sends a clamped set-point change. It never runs automatically and never touches
> anything else on the device.

Everything here is confirmed from the device's own web UI and a 13-hour real cook log.

## Design

- **The controller's own PID loop stays in charge.** This library never sits in the control
  path. If it crashes, the cook continues exactly as it would without it.
- **The only write it can send is the set point** (`set_setpoint`), via `POST
  /ajax/setgrillset` with a form-encoded body (`setpoint=<int>`, *not* JSON — confirmed from
  the device's own UI code). It is rejected, not clamped, if out of range or not a multiple of
  5, and it is never sent automatically.
- **The local API is unauthenticated LAN HTTP.** Every payload is treated as untrusted input:
  fields are type-checked, and `999` readings are translated to `None`.
- The client never retries. A failed call raises; callers (e.g. an HA coordinator) decide what
  counts as "offline."

## Install

```bash
pip install pysmobot  # not yet published to PyPI
```

## Usage

```python
import asyncio
from pysmobot import SmobotClient

async def main() -> None:
    async with SmobotClient("192.168.1.130") as client:
        status = await client.get_status()
        print(status.grill_f, status.setpoint_f, status.lid_open)

        # The only write this library sends, and never automatically:
        await client.set_setpoint(225)

asyncio.run(main())
```

### `SmobotStatus` fields

| Field | Meaning |
|---|---|
| `grill_f`, `food1_f`, `food2_f` | °F, or `None` if the device reported `999` (no reading / probe unplugged) |
| `setpoint_f` | Current set point, °F |
| `damper_pct` | Damper output, 0-100, or `None` if the device reported `999` (seen right after a reboot) |
| `lid_open` | `True`/`False` from the controller's own lid detection, or `None` if unrecognized. **Not reliable** — it has missed real lid openings outright, and on one cook it stuck at `True` for 8.5+ hours with the lid closed and the damper controlling normally. Treat it as a hint, never ground truth. |
| `pid_error`, `pid_p`, `pid_i`, `pid_d` | PID terms, or `None` if the device reported `999` (seen right after a reboot). `pid_error` also freezes - without going to `None` - while the lid is flagged open, so it isn't always `setpoint_f - grill_f` live |
| `kp`, `ki`, `kd` | PID gains |
| `timer` | Cook timer string as shown on the device UI |
| `controlling` | Whether the controller is actively driving the damper (`ds == 1`). `False` in manual mode, during a damper fault, and right after a reboot |
| `damper_fault` | Best guess from a status bitfield - **provisional**, based on a single observation (damper motor unplugged). `False` does not confirm the damper is fine |
| `flg`, `ds`, `sot` | Undecoded status fields, passed through as-is (also the raw inputs behind `damper_fault` and `controlling`) |
| `raw` | The full original JSON payload, so new firmware fields are never lost |

## CLI

```bash
python -m pysmobot status --host 192.168.1.130
python -m pysmobot watch --host 192.168.1.130 --interval 5 --csv out.csv
```

`watch` logs readings to CSV for a real cook. Neither command can set a set point.

## Development

```bash
uv sync
uv run pytest
uv run ruff check .
uv run mypy src
```

Tests run against recorded device payloads in `tests/fixtures/`, taken from a real 13-hour
cook log.

## Credit

[`eavanvalkenburg/smobot`](https://github.com/eavanvalkenburg/smobot) (MIT, 2022-23) was prior
work exploring this same device's API.

## License

[MIT](LICENSE) © Greg Fisbeck and smobot-community contributors.
