"""Typed representation of a Smobot `/ajax/smobot` status payload."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .exceptions import SmobotResponseError

_NO_READING = 999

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


def _temperature(value: int) -> int | None:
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
    damper_pct: int
    lid_open: bool | None
    """Whether the controller currently flags the lid as open.

    This is the *controller's* own detection (`ld`): 2 -> True, 1 -> False,
    anything else -> None. It is not reliable - on a 13-hour cook the device
    only caught 4 of 7 real lid openings, so treat a `False`/`None` here as
    "not flagged," not "definitely closed."
    """
    pid_error: int
    pid_p: int
    pid_i: int
    pid_d: int
    kp: int
    ki: int
    kd: int
    timer: str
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
            grill_f=_temperature(ints["grl"]),
            food1_f=_temperature(ints["fd1"]),
            food2_f=_temperature(ints["fd2"]),
            setpoint_f=ints["set"],
            damper_pct=ints["dpr"],
            lid_open=lid_open,
            pid_error=ints["err"],
            pid_p=ints["p"],
            pid_i=ints["i"],
            pid_d=ints["d"],
            kp=ints["kp"],
            ki=ints["ki"],
            kd=ints["kd"],
            timer=strs["time"],
            flg=ints["flg"],
            ds=ints["ds"],
            sot=ints["sot"],
            raw=data,
        )
