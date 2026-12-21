"""Read Battle.net's own client log to tell when it is ready and whether a game started.

Lines look like "I 2026-12-21 18:12:19.582 [Frontend] {Main} Attempting to show main window",
with the time in UTC. Only lines at or after `since` (seconds since 1970) count.
"""
import calendar
import re
import time

from . import sample

_STAMP = re.compile(r"^\w\s(\d{4})-(\d\d)-(\d\d)\s(\d\d):(\d\d):(\d\d)")
READY_MARKER = "attempting to show main window"
LAUNCH_MARKERS = ("launchbinary:", "game is running")


def _line_time(line: str):
    m = _STAMP.match(line)
    if not m:
        return None
    return calendar.timegm(tuple(int(x) for x in m.groups()) + (0, 0, 0))


def _seen(roots: list, since: float, markers) -> bool:
    for path in sample._client_log_paths(roots)[:1]:  # the newest log is the running one
        data = sample._tail(path) or b""
        for line in data.decode("utf-8", errors="replace").splitlines():
            t = _line_time(line)
            if t is not None and t >= since - 1 and any(k in line.lower() for k in markers):
                return True
    return False


def launcher_ready(roots: list, since: float) -> bool:
    """True once Battle.net has shown its main window since `since`."""
    return _seen(roots, since, (READY_MARKER,))


def game_launched(roots: list, since: float) -> bool:
    """True once Battle.net has started a game since `since`."""
    return _seen(roots, since, LAUNCH_MARKERS)
