import os
import signal

from .games import WOW, Game

LAUNCHER_NAMES = ["Battle.net.exe"]


def _cmdlines(proc_root: str):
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
        yield int(entry), raw.replace(b"\0", b" ").decode("utf-8", "replace")


def _matches(cmdline: str, names) -> bool:
    lowered = cmdline.lower()
    return any(n.lower() in lowered for n in names)


def matching_cmdlines(names: list, proc_root: str = "/proc") -> list:
    """Command lines, in their original case, that contain any name."""
    return [cmd.strip() for _, cmd in _cmdlines(proc_root) if _matches(cmd, names)]


def find_pids(names: list, proc_root: str = "/proc") -> list:
    return sorted(pid for pid, cmd in _cmdlines(proc_root) if _matches(cmd, names))


def is_running(game: Game, proc_root: str = "/proc") -> bool:
    return bool(find_pids(game.process_names, proc_root))


def close_launcher(proc_root: str = "/proc", kill=os.kill, game_process_names=None) -> int:
    """Send SIGTERM to the Battle.net launcher. Never touches a game process."""
    game_names = game_process_names if game_process_names is not None else WOW.process_names
    count = 0
    for pid, cmd in _cmdlines(proc_root):
        if _matches(cmd, LAUNCHER_NAMES) and not _matches(cmd, game_names):
            try:
                kill(pid, signal.SIGTERM)
                count += 1
            except OSError:
                pass
    return count
