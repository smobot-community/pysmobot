"""Exceptions raised by pysmobot."""


class SmobotError(Exception):
    """Base class for all pysmobot errors."""


class SmobotConnectionError(SmobotError):
    """The device could not be reached (timeout, connection refused, host down)."""


class SmobotResponseError(SmobotError):
    """The device responded, but the response was not a usable status payload.

    Covers a non-200 status, a body that isn't valid JSON, and a payload missing
    fields the client relies on. The local API is unauthenticated LAN HTTP, so the
    payload is treated as untrusted input rather than assumed well-formed.
    """
