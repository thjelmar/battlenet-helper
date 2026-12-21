"""Detect installed Battle.net games from Battle.net's product.db.

product.db is a protobuf file (Blizzard doesn't document it). The layout below
was read from a real file: the top level repeats field 1, one message per
installed product, and each holds field 1 = uid, field 2 = product code.
Nothing here raises: any problem gives an empty list.
"""
import os
import shlex
import time
from pathlib import Path

from .games import Game
from .sample import default_roots, find_product_dbs

NOT_GAMES = {"agent", "battle.net", "bdko"}

# uid -> (display name, program names to look for in command lines).
# Only fenris, hs_beta and the WoW family are seen in a real sample; the
# program names for fenris and hs_beta are not yet confirmed on a Deck.
KNOWN = {
    "fenris": ("Diablo IV", ["Diablo IV.exe"]),
    "hs_beta": ("Hearthstone", ["Hearthstone.exe"]),
    "wow": ("World of Warcraft", None),
    "wow_classic": ("WoW Classic", None),
    "wow_classic_era": ("WoW Classic Era", None),
    "wow_classic_anniversary": ("WoW Classic Anniversary", None),
    # "wowf" is inferred from a third-party Lutris installer (launch WoWF); confirm on the Deck
    "wowf": ("World of Warcraft: Forever", None),
    "d3": ("Diablo III", ["Diablo III64.exe"]),
    "s2": ("StarCraft II", ["SC2_x64.exe"]),
    "pro": ("Overwatch", ["Overwatch.exe"]),
    "w3": ("Warcraft III", ["Warcraft III.exe"]),
}

WINDOWS_LAUNCHER = "C:\\Program Files (x86)\\Battle.net\\Battle.net Launcher.exe"


def _varint(b: bytes, i: int):
    result = shift = 0
    while True:
        if i >= len(b):
            raise ValueError("truncated")
        c = b[i]
        i += 1
        result |= (c & 0x7F) << shift
        shift += 7
        if not c & 0x80:
            return result, i
        if shift > 63:
            raise ValueError("bad varint")


def _fields(b: bytes):
    """Yield (field number, wire type, value). Raises ValueError on bad data."""
    i = 0
    while i < len(b):
        key, i = _varint(b, i)
        field, wire = key >> 3, key & 7
        if wire == 0:
            value, i = _varint(b, i)
        elif wire == 2:
            n, i = _varint(b, i)
            if i + n > len(b):
                raise ValueError("truncated")
            value, i = b[i:i + n], i + n
        elif wire == 1:
            value, i = b[i:i + 8], i + 8
        elif wire == 5:
            value, i = b[i:i + 4], i + 4
        else:
            raise ValueError("bad wire type")
        yield field, wire, value


def _make_game(uid: str) -> Game:
    is_wow = uid.startswith("wow")  # every WoW version runs Wow.exe, told apart by -uid
    default_name = f"WoW ({uid})" if is_wow else uid
    name, procs = KNOWN.get(uid, (default_name, None if is_wow else []))
    if procs is None:
        procs = [f"-uid {uid} "]
    return Game(name, uid, list(procs))


def parse_product_db(data: bytes) -> list:
    try:
        games = []
        for field, wire, value in _fields(data):
            if field != 1 or wire != 2:
                continue
            uid = None
            for f, w, v in _fields(value):
                if f == 1 and w == 2:
                    uid = v.decode("utf-8")
                    break
            if uid and uid not in NOT_GAMES:
                games.append(_make_game(uid))
        return games
    except (ValueError, UnicodeDecodeError):
        return []


class Detector:
    """Finds product.db once, then re-reads it only when it changes."""

    def __init__(self, roots=None, retry_seconds: float = 30, clock=time.monotonic):
        self.roots = roots if roots is not None else default_roots()
        self.retry_seconds = retry_seconds
        self.clock = clock
        self.db_path = None
        self._mtime = None
        self._games = []
        self._last_search = None

    def _locate(self):
        now = self.clock()
        if self._last_search is not None and now - self._last_search < self.retry_seconds:
            return
        self._last_search = now
        found = find_product_dbs(self.roots)
        self.db_path = found[0] if found else None
        self._mtime = None

    def games(self) -> list:
        if self.db_path and not os.path.exists(self.db_path):
            self.db_path = None
        if not self.db_path:
            self._locate()
        if not self.db_path:
            self._games = []
            return []
        try:
            mtime = os.path.getmtime(self.db_path)
            if mtime != self._mtime:
                with open(self.db_path, "rb") as f:
                    self._games = parse_product_db(f.read())
                self._mtime = mtime
        except OSError:
            self._games = []
        return list(self._games)


def suggest_command(db_path) -> str:
    """A command that starts Battle.net inside the Proton prefix that holds db_path.

    Returns "" when db_path isn't in a Steam compatdata prefix or Proton
    Experimental isn't installed next to it.
    """
    if not db_path:
        return ""
    parts = Path(db_path).parts
    try:
        pfx = parts.index("pfx")
        steamapps = parts.index("steamapps")
    except ValueError:
        return ""
    compat = Path(*parts[:pfx])
    steam_root = Path(*parts[:steamapps])
    proton = steam_root / "steamapps" / "common" / "Proton - Experimental" / "proton"
    if not proton.is_file():
        return ""
    return shlex.join([
        "env",
        f"STEAM_COMPAT_CLIENT_INSTALL_PATH={steam_root}",
        f"STEAM_COMPAT_DATA_PATH={compat}",
        str(proton),
        "run",
        WINDOWS_LAUNCHER,
    ])
