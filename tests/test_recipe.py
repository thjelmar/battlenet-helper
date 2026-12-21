from bnet.recipe import build_forward_command, find_recipe

STEAM = "/home/deck/.local/share/Steam"
COMPAT = STEAM + "/steamapps/compatdata/NonSteamLaunchers"
EXE = COMPAT + "/pfx/drive_c/Program Files (x86)/Battle.net/Battle.net.exe"
ENTRY = STEAM + "/steamapps/common/SteamLinuxRuntime_sniper/_v2-entry-point"
PROTON = STEAM + "/compatibilitytools.d/GE-Proton10-3/proton"


def write_proc(root, pid, argv):
    d = root / str(pid)
    d.mkdir()
    (d / "cmdline").write_bytes(b"\0".join(a.encode() for a in argv) + b"\0")


def reaper(entry=True, exe=EXE):
    argv = ["/x/reaper", "SteamLaunch", "AppId=3310729740", "--"]
    if entry:
        argv += [ENTRY, "--verb=waitforexitandrun", "--"]
    argv += [PROTON, "waitforexitandrun", exe, "--exec=launch WTCG", "battlenet://WTCG"]
    return argv


def test_finds_recipe_with_container_runtime(tmp_path):
    write_proc(tmp_path, 1, ["bash"])
    write_proc(tmp_path, 2, reaper())
    r = find_recipe(str(tmp_path))
    assert r == {"entry": ENTRY, "proton": PROTON, "exe": EXE, "compat": COMPAT, "steam_root": STEAM}


def test_prefers_the_process_that_shows_the_container_runtime(tmp_path):
    # Steam leaves several processes that mention Proton; the python3 one has no runtime part
    write_proc(tmp_path, 1, ["python3", PROTON, "waitforexitandrun", EXE, "--exec=launch WTCG"])
    write_proc(tmp_path, 2, reaper())
    assert find_recipe(str(tmp_path))["entry"] == ENTRY


def test_finds_recipe_without_container_runtime(tmp_path):
    write_proc(tmp_path, 2, reaper(entry=False))
    r = find_recipe(str(tmp_path))
    assert r["entry"] is None and r["proton"] == PROTON


def test_no_recipe_when_battlenet_is_not_running(tmp_path):
    write_proc(tmp_path, 1, ["bash"])
    write_proc(tmp_path, 2, reaper(exe=COMPAT + "/pfx/drive_c/Games/other.exe"))
    assert find_recipe(str(tmp_path)) is None
    assert find_recipe(str(tmp_path / "nope")) is None


def test_forward_command_with_container_runtime():
    r = {"entry": ENTRY, "proton": PROTON, "exe": EXE, "compat": COMPAT, "steam_root": STEAM}
    assert build_forward_command(r, "wowf") == [
        "env", f"STEAM_COMPAT_CLIENT_INSTALL_PATH={STEAM}", f"STEAM_COMPAT_DATA_PATH={COMPAT}",
        ENTRY, "--verb=run", "--", PROTON, "run", EXE, "--exec=launch wowf",
    ]


def test_forward_command_without_container_runtime():
    r = {"entry": None, "proton": PROTON, "exe": EXE, "compat": COMPAT, "steam_root": STEAM}
    assert build_forward_command(r, "fenris")[3:] == [PROTON, "run", EXE, "--exec=launch fenris"]
