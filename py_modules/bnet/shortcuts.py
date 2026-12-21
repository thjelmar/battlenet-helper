"""Find the Battle.net entry in Steam's list of non-Steam games.

Steam keeps that list in userdata/<id>/config/shortcuts.vdf, in its binary
"VDF" format: a type byte, a key, then a value. Types: 0 = nested map,
1 = string, 2 = 32-bit number, 7 = 64-bit number, 8 = end of map.
Nothing here raises: any problem gives None.
"""
import glob
import os
import struct


def _cstring(data: bytes, pos: int):
    end = data.index(b"\0", pos)
    return data[pos:end].decode("utf-8", "replace"), end + 1


def _parse_map(data: bytes, pos: int):
    out = {}
    while pos < len(data):
        kind = data[pos]
        pos += 1
        if kind == 8:
            return out, pos
        key, pos = _cstring(data, pos)
        key = key.lower()
        if kind == 0:
            out[key], pos = _parse_map(data, pos)
        elif kind == 1:
            out[key], pos = _cstring(data, pos)
        elif kind == 2:
            out[key] = struct.unpack_from("<i", data, pos)[0]
            pos += 4
        elif kind == 7:
            out[key] = struct.unpack_from("<Q", data, pos)[0]
            pos += 8
        else:
            raise ValueError(f"unknown VDF type {kind}")
    return out, pos


def parse_vdf(data: bytes) -> dict:
    """Parse shortcuts.vdf into nested dicts with lower-case keys. Raises on bad data."""
    return _parse_map(data, 0)[0]


def default_steam_root() -> str:
    return os.path.expanduser("~/.local/share/Steam")


def find_battlenet_shortcuts(steam_root: str = None) -> list:
    """Every non-Steam shortcut that looks like Battle.net, in file order."""
    root = steam_root or default_steam_root()
    pattern = os.path.join(root, "userdata", "*", "config", "shortcuts.vdf")
    found = []
    for path in sorted(glob.glob(pattern)):
        try:
            with open(path, "rb") as f:
                shortcuts = parse_vdf(f.read()).get("shortcuts", {})
            for entry in shortcuts.values():
                name = str(entry.get("appname", ""))
                exe = str(entry.get("exe", ""))
                if "battle.net" not in (name + exe).lower():
                    continue
                appid = entry["appid"] & 0xFFFFFFFF  # Steam stores it as a signed number
                options = str(entry.get("launchoptions", ""))
                found.append({
                    "appid": appid,
                    "gameid": str((appid << 32) | 0x02000000),
                    "name": name,
                    "exe": exe,
                    "launch_options": options,
                    "starts_a_game": "--exec" in options.lower() or "battlenet://" in options.lower(),
                })
        except (OSError, ValueError, KeyError, IndexError, struct.error, AttributeError):
            continue
    return found


def find_battlenet_shortcut(steam_root: str = None):
    """The shortcut to start Battle.net with: one that doesn't also start a game, if any."""
    found = find_battlenet_shortcuts(steam_root)
    plain = [s for s in found if not s["starts_a_game"]]
    return (plain or found or [None])[0]
