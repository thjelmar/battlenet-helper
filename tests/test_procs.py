import signal

from bnet.games import WOW
from bnet.procs import close_launcher, find_pids, is_running


def make_proc(root, pid, cmdline):
    d = root / str(pid)
    d.mkdir()
    (d / "cmdline").write_bytes(cmdline.replace(" ", "\0").encode() + b"\0")


def test_find_pids_matches_case_insensitive(tmp_path):
    make_proc(tmp_path, 10, "Z:\\games\\wow.EXE -launch")
    make_proc(tmp_path, 11, "other")
    assert find_pids(["Wow.exe"], str(tmp_path)) == [10]


def test_is_running_false_when_absent(tmp_path):
    make_proc(tmp_path, 11, "other")
    assert is_running(WOW, str(tmp_path)) is False


def test_close_launcher_terminates_only_launcher(tmp_path):
    make_proc(tmp_path, 20, "Battle.net.exe --foo")
    make_proc(tmp_path, 21, "Wow.exe")
    killed = []
    n = close_launcher(str(tmp_path), kill=lambda pid, sig: killed.append((pid, sig)))
    assert n == 1
    assert killed == [(20, signal.SIGTERM)]


def test_close_launcher_skips_pid_matching_game(tmp_path):
    make_proc(tmp_path, 30, "Battle.net.exe Wow.exe")
    killed = []
    n = close_launcher(str(tmp_path), kill=lambda pid, sig: killed.append(pid))
    assert n == 0 and killed == []


def test_unreadable_proc_entry_is_ignored(tmp_path):
    (tmp_path / "40").mkdir()
    make_proc(tmp_path, 41, "Wow.exe")
    (tmp_path / "notapid").mkdir()
    assert find_pids(["Wow.exe"], str(tmp_path)) == [41]
