import os
import shlex
import subprocess
import time

from .games import Game
from .settings import Settings

MAX_LOG_BYTES = 200_000


class LaunchError(Exception):
    pass


def battlenet_command(s: Settings) -> list:
    cmd = shlex.split(s.battlenet_launch_command or "")
    if not cmd:
        raise LaunchError("Battle.net launch command is not set")
    return cmd


def game_command(game: Game, s: Settings) -> list:
    return battlenet_command(s) + [f"--exec=launch {game.product_code}"]


def _open_log(log_path: str, cmd: list):
    """Open the log for the child's output and write a header line. None on failure."""
    try:
        too_big = os.path.exists(log_path) and os.path.getsize(log_path) > MAX_LOG_BYTES
        f = open(log_path, "w" if too_big else "a", encoding="utf-8")
        f.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} {shlex.join(cmd)}\n")
        f.flush()
        return f
    except OSError:
        return None


def start(cmd: list, popen=subprocess.Popen, log_path=None):
    """Start a program detached. Its output goes to log_path when given.

    Returns whatever popen returns, so the caller can check poll() later.
    """
    log = _open_log(log_path, cmd) if log_path else None
    try:
        return popen(cmd, start_new_session=True, stdin=subprocess.DEVNULL,
                     stdout=log if log else subprocess.DEVNULL,
                     stderr=subprocess.STDOUT if log else subprocess.DEVNULL)
    finally:
        if log:
            log.close()
