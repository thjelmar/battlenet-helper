import os
import time
from datetime import datetime, timezone

from bnet.ready import launcher_ready, game_launched


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.000")


def _log(tmp_path, text, age=0):
    logs = tmp_path / "NS" / "pfx" / "drive_c" / "users" / "steamuser" / "AppData" / "Local" / "Battle.net" / "Logs"
    logs.mkdir(parents=True, exist_ok=True)
    p = logs / "battle.net-1.log"
    p.write_text(text)
    t = time.time() - age
    os.utime(p, (t, t))
    return str(tmp_path)


def test_not_ready_until_main_window_line_appears(tmp_path):
    root = _log(tmp_path, f"I {_now()} [Main] Command line arguments\n")
    assert not launcher_ready([root], time.time() - 60)
    root = _log(tmp_path, f"I {_now()} [Frontend] {{Main}} Attempting to show main window. x\n")
    assert launcher_ready([root], time.time() - 60)


def test_ignores_a_log_from_before_this_start(tmp_path):
    root = _log(tmp_path, "I 2020-01-01 00:00:00.000 [Frontend] {Main} Attempting to show main window.\n", age=3600)
    assert not launcher_ready([root], time.time() - 60)


def test_game_launched_sees_launch_lines(tmp_path):
    root = _log(tmp_path, f"I {_now()} [GameLaunchController] {{Main}} LaunchBinary: uid=wowf\n")
    assert game_launched([root], time.time() - 60)
    root = _log(tmp_path, f"D {_now()} [GameController] {{Main}} Selecting game family by id: WoWF\n")
    assert not game_launched([root], time.time() - 60)
