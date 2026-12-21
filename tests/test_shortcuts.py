import struct

from bnet.shortcuts import find_battlenet_shortcut, find_battlenet_shortcuts, parse_vdf


def s(key, value):
    return b"\x01" + key.encode() + b"\0" + value.encode() + b"\0"


def i(key, value):
    return b"\x02" + key.encode() + b"\0" + struct.pack("<i", value)


def entry(index, appid, name, exe, options=""):
    body = i("appid", appid) + s("AppName", name) + s("Exe", exe) + s("LaunchOptions", options) + b"\x08"
    return b"\x00" + str(index).encode() + b"\0" + body


def vdf(*entries):
    return b"\x00shortcuts\0" + b"".join(entries) + b"\x08\x08"


def write_vdf(tmp_path, data, user="1234"):
    cfg = tmp_path / "Steam" / "userdata" / user / "config"
    cfg.mkdir(parents=True)
    (cfg / "shortcuts.vdf").write_bytes(data)
    return str(tmp_path / "Steam")


def test_parse_reads_nested_entries_and_lowercases_keys():
    data = vdf(entry(0, 5, "Game", "/x/game.sh", "--opt"))
    out = parse_vdf(data)
    assert out["shortcuts"]["0"]["appname"] == "Game"
    assert out["shortcuts"]["0"]["launchoptions"] == "--opt"
    assert out["shortcuts"]["0"]["appid"] == 5


def test_finds_battlenet_shortcut_and_computes_game_id(tmp_path):
    signed = 2569001334 - 2**32  # Steam stores the app id as a signed number
    root = write_vdf(tmp_path, vdf(
        entry(0, 111, "Other", "/x/other"),
        entry(1, signed, "Battle.net", '"/home/deck/Battle.net Launcher.exe"', "--in-process-gpu"),
    ))
    found = find_battlenet_shortcut(root)
    assert found["appid"] == 2569001334
    assert found["gameid"] == "11033776712943927296"
    assert found["name"] == "Battle.net"
    assert found["launch_options"] == "--in-process-gpu"


def test_prefers_a_shortcut_that_does_not_start_a_game(tmp_path):
    root = write_vdf(tmp_path, vdf(
        entry(0, 1, "Hearthstone", "/x/Battle.net.exe", '%command% --exec="launch WTCG" battlenet://WTCG'),
        entry(1, 2, "Battle.net", "/x/Battle.net Launcher.exe", ""),
    ))
    assert find_battlenet_shortcut(root)["appid"] == 2
    assert [s["appid"] for s in find_battlenet_shortcuts(root)] == [1, 2]


def test_falls_back_to_a_game_shortcut_when_no_plain_one_exists(tmp_path):
    root = write_vdf(tmp_path, vdf(
        entry(0, 1, "Hearthstone", "/x/Battle.net.exe", '%command% --exec="launch WTCG"'),
    ))
    found = find_battlenet_shortcut(root)
    assert found["appid"] == 1 and found["starts_a_game"] is True


def test_matches_on_exe_when_the_name_differs(tmp_path):
    root = write_vdf(tmp_path, vdf(entry(0, 7, "Blizzard", "C:/Program Files (x86)/Battle.net/Battle.net Launcher.exe")))
    assert find_battlenet_shortcut(root)["appid"] == 7


def test_none_when_missing_or_unreadable(tmp_path):
    assert find_battlenet_shortcut(str(tmp_path / "nothing")) is None
    root = write_vdf(tmp_path, vdf(entry(0, 1, "Other", "/x")))
    assert find_battlenet_shortcut(root) is None
    root2 = write_vdf(tmp_path / "b", b"\xff\xff garbage")
    assert find_battlenet_shortcut(root2) is None
