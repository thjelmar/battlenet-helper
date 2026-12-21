"""Copy how Steam started Battle.net, so a game can be sent to the running copy.

Steam starts a non-Steam game with a command like:
  reaper SteamLaunch AppId=N -- <runtime>/_v2-entry-point --verb=waitforexitandrun --
      <proton dir>/proton waitforexitandrun <Battle.net.exe> <arguments>
We read that command from /proc and reuse the same runtime, Proton and
prefix. Using a different Proton version than the prefix was made with makes
Proton try to "upgrade" the prefix, so this must match exactly.
Nothing here raises: any problem gives None.
"""
import os


def _argvs(proc_root: str):
    try:
        entries = os.listdir(proc_root)
    except OSError:
        return
    for entry in entries:
        if not entry.isdigit():
            continue
        try:
            with open(os.path.join(proc_root, entry, "cmdline"), "rb") as f:
                raw = f.read()
        except OSError:
            continue
        yield [a.decode("utf-8", "replace") for a in raw.split(b"\0") if a]


def _recipe_from_argv(argv: list):
    for i in range(len(argv) - 2):
        if not argv[i].endswith("/proton") or argv[i + 1] != "waitforexitandrun":
            continue
        exe = argv[i + 2]
        if "battle.net" not in os.path.basename(exe).lower():
            continue
        entry = None
        if i >= 3 and argv[i - 1] == "--" and argv[i - 2].startswith("--verb=") \
                and argv[i - 3].endswith("_v2-entry-point"):
            entry = argv[i - 3]
        compat, sep, _ = exe.partition("/pfx/")
        if not sep:
            continue
        steam_root = compat.partition("/steamapps/compatdata/")[0]
        return {"entry": entry, "proton": argv[i], "exe": exe, "compat": compat, "steam_root": steam_root}
    return None


def find_recipe(proc_root: str = "/proc"):
    """Prefer the process that shows the container runtime; several processes mention Proton."""
    found = [r for r in (_recipe_from_argv(a) for a in _argvs(proc_root)) if r]
    with_runtime = [r for r in found if r["entry"]]
    return (with_runtime or found or [None])[0]


def build_forward_command(recipe: dict, uid: str) -> list:
    """A command that sends '--exec=launch <uid>' to the running Battle.net."""
    cmd = [
        "env",
        f"STEAM_COMPAT_CLIENT_INSTALL_PATH={recipe['steam_root']}",
        f"STEAM_COMPAT_DATA_PATH={recipe['compat']}",
    ]
    if recipe["entry"]:
        cmd += [recipe["entry"], "--verb=run", "--"]
    return cmd + [recipe["proton"], "run", recipe["exe"], f"--exec=launch {uid}"]
