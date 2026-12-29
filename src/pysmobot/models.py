"""Typed representation of a Smobot `/ajax/smobot` status payload."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .exceptions import SmobotResponseError

_NO_READING = 999
_DAMPER_FAULT_BIT = 512

# Keys the device has always sent, per notes/api.md. A payload missing any of these
# is treated as malformed rather than guessed at.
_REQUIRED_INT_KEYS = (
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
_REQUIRED_STR_KEYS = ("time",)


def _require_int(data: dict[str, Any], key: str) -> int:
    if key not in data:
        raise SmobotResponseError(f"missing required field {key!r}")
    value = data[key]
    # bool is a subclass of int in Python; the device never sends booleans.
    if isinstance(value, bool) or not isinstance(value, int):
        raise SmobotResponseError(f"field {key!r} is {value!r}, expected an int")
    return value


def _require_str(data: dict[str, Any], key: str) -> str:
    if key not in data:
        raise SmobotResponseError(f"missing required field {key!r}")
    value = data[key]
    if not isinstance(value, str):
        raise SmobotResponseError(f"field {key!r} is {value!r}, expected a str")
    return value


def _sentinel(value: int) -> int | None:
    """Map the device's `999` "no reading" sentinel to `None`."""
    return None if value == _NO_READING else value


@dataclass(frozen=True, slots=True)
class SmobotStatus:
    """A single reading from `GET /ajax/smobot`.

    All temperatures are degrees Fahrenheit, as reported by the device.
    """

    grill_f: int | None
    food1_f: int | None
    food2_f: int | None
    setpoint_f: int
    damper_pct: int | None
    """Damper output, 0-100. `None` if the device reported `999` (seen after a reboot,
    before the controller starts driving the damper again)."""
    lid_open: bool | None
    """Whether the controller currently flags the lid as open.

    This is the *controller's* own detection (`ld`): 2 -> True, 1 -> False,
    anything else -> None. Treat this as a hint, not ground truth: on one cook it missed
    4 of 7 real lid openings, and on another it stuck at `True` for 8.5+ hours with the
    lid closed and the damper controlling normally. Keep a rate-of-drop fallback for
    anything safety-relevant.
    """
    pid_error: int | None
    pid_p: int | None
    pid_i: int | None
    pid_d: int | None
    """PID terms. `None` if the device reported `999` (seen after a reboot, before the
    controller resumes computing them). `pid_error` also freezes - without going to
    `None` - while the lid is flagged open, so it isn't always `setpoint_f - grill_f`."""
    kp: int
    ki: int
    kd: int
    timer: str
    controlling: bool
    """Whether the controller is actively driving the damper (`ds == 1`). `False` in
    manual mode, during a damper fault, and right after a reboot."""
    damper_fault: bool
    """Best guess from `flg` bit 512 - **provisional, based on a single observation**
    (damper motor unplugged). `False` does not confirm the damper is fine."""
    flg: int
    ds: int
    sot: int
    raw: dict[str, Any]

    @classmethod
    def from_json(cls, data: Any) -> SmobotStatus:
        if not isinstance(data, dict):
            raise SmobotResponseError(f"expected a JSON object, got {type(data).__name__}")

        ints = {key: _require_int(data, key) for key in _REQUIRED_INT_KEYS}
        strs = {key: _require_str(data, key) for key in _REQUIRED_STR_KEYS}

        ld = ints["ld"]
        lid_open = True if ld == 2 else False if ld == 1 else None

        return cls(
            grill_f=_sentinel(ints["grl"]),
            food1_f=_sentinel(ints["fd1"]),
            food2_f=_sentinel(ints["fd2"]),
            setpoint_f=ints["set"],
            damper_pct=_sentinel(ints["dpr"]),
            lid_open=lid_open,
            pid_error=_sentinel(ints["err"]),
            pid_p=_sentinel(ints["p"]),
            pid_i=_sentinel(ints["i"]),
            pid_d=_sentinel(ints["d"]),
            kp=ints["kp"],
            ki=ints["ki"],
            kd=ints["kd"],
            timer=strs["time"],
            controlling=ints["ds"] == 1,
            damper_fault=bool(ints["flg"] & _DAMPER_FAULT_BIT),
            flg=ints["flg"],
            ds=ints["ds"],
            sot=ints["sot"],
            raw=data,
        )
