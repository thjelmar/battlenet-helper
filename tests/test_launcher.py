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


def test_start_uses_no_shell_and_new_session():
    calls = []
    start(["a", "b"], popen=lambda cmd, **kw: calls.append((cmd, kw)))
    cmd, kw = calls[0]
    assert cmd == ["a", "b"]
    assert not kw.get("shell")
    assert kw["start_new_session"] is True
