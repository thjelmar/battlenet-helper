"""Patch status for Battle.net games, read from Battle.net's own local files.

Blizzard has no public API, so this reads two things inside the Proton prefix:
- the Agent's newest Operations log: an unfinished OP_UPDATE/OP_INSTALL/... for a game means
  it's downloading. (Only the Agent updating itself has been seen so far; the lines for a
  game patch are assumed to look the same.)
- the Battle.net client's own log: "InstallState (<uid>): currentOperation=UpToDate". The
  client only writes this while it runs, so it's trusted only while Battle.net is running.
Anything else is "unknown". Nothing here raises.
"""
import calendar
import glob
import os
import re
import time

from . import sample
from .games import Game

UP_TO_DATE = "up_to_date"
UPDATE_NEEDED = "update_needed"
DOWNLOADING = "downloading"
UNKNOWN = "unknown"

STALE_SECONDS = 30 * 60  # an unfinished operation in a log this old is probably a crash
NOT_GAMES = {"agent", "battle.net"}
IGNORED_OPS = {"OP_VERSION"}  # quick version checks that run all the time
READ_BYTES = 300_000

_START = re.compile(r"(?:Queue operation - |replaced by )(OP_[A-Z_]+) for '([^']+)'")
_DONE = re.compile(r"(OP_[A-Z_]+) for '([^']+)' completed")
_STATE = re.compile(r"InstallState \(([^)]+)\): currentOperation=(\w+)")
_PROGRESS = re.compile(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)[^\n]*?InstallState \(([^)]+)\):[^\n]*?\bprogress=([\d.]+)")
_STAMP = re.compile(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)")

_agent_dirs: dict = {}


def _agent_dir(data_dir: str):
    cached = _agent_dirs.get(data_dir)
    if cached and os.path.isdir(cached):
        return cached
    try:
        dbs = sample.find_product_dbs([data_dir])
    except OSError:
        dbs = []
    if not dbs:
        return None
    _agent_dirs[data_dir] = os.path.dirname(dbs[0])
    return _agent_dirs[data_dir]


def _read(path: str) -> str:
    data = sample._tail(path, READ_BYTES)
    return (data or b"").decode("utf-8", errors="replace")


def _epoch(stamp: str) -> float:
    """Seconds since 1970 for a log time such as '2026-12-21 18:26:49' (the logs use UTC)."""
    return calendar.timegm(time.strptime(stamp, "%Y-%m-%d %H:%M:%S"))


def _active_operations(data_dir: str, now: float) -> dict:
    """uid -> (operation, start time) for every game operation that started and hasn't completed."""
    agent = _agent_dir(data_dir)
    if not agent:
        return {}
    logs = glob.glob(os.path.join(agent, "Agent.*", "Logs", "Operations-*.log"))
    if not logs:
        return {}
    newest = max(logs, key=os.path.getmtime)
    if now - os.path.getmtime(newest) > STALE_SECONDS:
        return {}
    active = {}
    for line in _read(newest).splitlines():
        done = _DONE.search(line)
        if done:
            active.pop(done.group(2), None)
            continue
        start = _START.search(line)
        if start and start.group(1) not in IGNORED_OPS and start.group(2) not in NOT_GAMES:
            stamp = _STAMP.search(line)
            active[start.group(2)] = (start.group(1), _epoch(stamp.group(1)) if stamp else 0.0)
    return active


def _client_state(data_dir: str, uid: str):
    """The last currentOperation the Battle.net client logged for this game, or None."""
    paths = [p for p in sample._client_log_paths([data_dir])
             if os.path.basename(p).startswith("battle.net-")]
    if not paths:
        return None
    state = None
    for uid_found, op in _STATE.findall(_read(paths[0])):
        if uid_found == uid:
            state = op
    return state


def _download_finished_at(data_dir: str, uid: str):
    """When the client last logged this game's download as complete (progress 1), or None if its
    newest progress line says it is still going. The Agent's log never marks a big game update
    as finished, but the client's does."""
    newest = None
    for path in sample._client_log_paths([data_dir]):
        if not os.path.basename(path).startswith("battle.net-"):
            continue
        for stamp, uid_found, value in _PROGRESS.findall(_read(path)):
            if uid_found != uid:
                continue
            try:
                when, progress = _epoch(stamp), float(value)
            except ValueError:
                continue
            if newest is None or when >= newest[0]:
                newest = (when, progress)
    return newest[0] if newest and newest[1] >= 1.0 else None


def _downloading(data_dir: str, now: float) -> dict:
    """uid -> operation for downloads that are really still going."""
    out = {}
    for uid, (op, started) in _active_operations(data_dir, now).items():
        finished = _download_finished_at(data_dir, uid)
        if finished is None or finished < started:
            out[uid] = op
    return out


def patch_state(game: Game, data_dir: str, launcher_running: bool = False, now: float = None,
                game_running: bool = False) -> str:
    try:
        now = time.time() if now is None else now
        if game.product_code in _downloading(data_dir, now):
            return DOWNLOADING
        if game.product_code in _active_operations(data_dir, now):
            return UP_TO_DATE  # the Agent never logged a finish, but the client says it is complete
        if launcher_running and not game_running:
            state = _client_state(data_dir, game.product_code)
            if state == "UpToDate":
                return UP_TO_DATE
            if state == "Update":  # seen: an update waiting for the player to press Update
                return UPDATE_NEEDED
        elif launcher_running and _client_state(data_dir, game.product_code) == "UpToDate":
            return UP_TO_DATE
    except Exception:
        pass
    # Battle.net won't start an outdated game, so a running one was up to date when it started.
    return UP_TO_DATE if game_running else UNKNOWN


def is_downloading(data_dir: str, now: float = None) -> bool:
    try:
        return bool(_downloading(data_dir, time.time() if now is None else now))
    except Exception:
        return False
