import pytest

from bnet.games import WOW
from bnet.launcher import LaunchError, battlenet_command, game_command, start
from bnet.settings import Settings


def test_empty_command_raises_launch_error():
    with pytest.raises(LaunchError, match="Battle.net launch command is not set"):
        battlenet_command(Settings())


def test_battlenet_command_splits_quoted_path():
    s = Settings(battlenet_launch_command='"/home/deck/My Games/bnet.sh" --flag')
    assert battlenet_command(s) == ["/home/deck/My Games/bnet.sh", "--flag"]


def test_game_command_appends_product_code():
    s = Settings(battlenet_launch_command="/opt/bnet.sh")
    assert game_command(WOW, s) == ["/opt/bnet.sh", "--exec=launch wow"]


def test_start_logs_command_and_sends_output_to_the_log(tmp_path):
    import subprocess

    log = tmp_path / "launch.log"
    calls = []

    def fake_popen(cmd, **kw):
        calls.append(kw)
        return "PROC"

    assert start(["a", "b c"], popen=fake_popen, log_path=str(log)) == "PROC"
    assert "a 'b c'" in log.read_text()
    assert calls[0]["stderr"] == subprocess.STDOUT
    assert calls[0]["stdout"] != subprocess.DEVNULL


def test_start_still_works_if_the_log_cannot_be_opened(tmp_path):
    calls = []
    start(["a"], popen=lambda cmd, **kw: calls.append(cmd), log_path=str(tmp_path / "no" / "dir" / "x.log"))
    assert calls == [["a"]]


def test_start_uses_no_shell_and_new_session():
    calls = []
    start(["a", "b"], popen=lambda cmd, **kw: calls.append((cmd, kw)))
    cmd, kw = calls[0]
    assert cmd == ["a", "b"]
    assert not kw.get("shell")
    assert kw["start_new_session"] is True
