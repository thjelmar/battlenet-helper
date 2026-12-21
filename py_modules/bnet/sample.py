"""Collect a small sample of Battle.net's local data for the plugin's builder.

Copies only product.db, a list of file names and sizes, the running
Battle.net/WoW programs, the launch-related lines of Battle.net's log, and the Agent's
patch result and recent operation logs. It never copies Battle.net.config (it can hold a
saved account name), and it skips the Windows user and system folders.
"""
import glob
import json
import os
import re
import zipfile

from . import procs

SKIP_DIRS = {"users", "windows", "program files", "program files (x86)", "steamapps"}
MAX_DEPTH = 10
PROCESS_PATTERNS = ["battle.net", "wow"]
TOP = "bnet-sample"


def default_roots(home: str = None) -> list:
    home = home or os.path.expanduser("~")
    return [
        os.path.join(home, ".local/share/Steam/steamapps/compatdata"),
        os.path.join(home, "Games"),
        os.path.join(home, ".var"),
    ]


def find_product_dbs(roots: list) -> list:
    found = []
    for root in roots:
        if not os.path.isdir(root):
            continue
        base_depth = root.rstrip(os.sep).count(os.sep)
        for dirpath, dirnames, filenames in os.walk(root):
            depth = dirpath.count(os.sep) - base_depth
            dirnames[:] = [d for d in dirnames
                           if d.lower() not in SKIP_DIRS and depth < MAX_DEPTH]
            for name in filenames:
                if name.lower() == "product.db":
                    found.append(os.path.join(dirpath, name))
    return sorted(found)


def _file_list(folder: str) -> str:
    lines = []
    for dirpath, _, filenames in os.walk(folder):
        for name in sorted(filenames):
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, folder).replace(os.sep, "/")
            try:
                size = os.path.getsize(full)
            except OSError:
                size = -1
            lines.append(f"{rel}\t{size}")
    return "\n".join(sorted(lines)) + "\n"


def _tail(path: str, max_bytes: int = 200_000):
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - max_bytes))
            return f.read()
    except OSError:
        return None


LOG_KEYWORDS = ("exec", "launch", "installstate", "command line", "commandline", "argv", "argument", "wowf")
MAX_LOG_LINES = 400
MAX_LINE_CHARS = 300


def _client_log_paths(roots: list) -> list:
    """The newest Battle.net client logs inside any Proton prefix under the roots."""
    found = []
    for root in roots:
        for pattern in ("*/pfx/drive_c/users/*/AppData/Local/Battle.net/Logs/*.log",
                        "*/pfx/drive_c/ProgramData/Battle.net/Logs/*.log"):
            found.extend(glob.glob(os.path.join(root, pattern)))
    found.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    return found[:3]


_NOT_INSTALLED = re.compile(r"InstallState \([^)]+\): currentOperation=Install currentOperationStatus=New\s*$")
MAX_EXEC_LINES = 200


def exec_window_text(roots: list) -> str:
    """Battle.net's own log from the first '--exec=' command on: what it did with each command.
    Lines that could hold an email address are left out."""
    paths = [p for p in _client_log_paths(roots) if os.path.basename(p).startswith("battle.net-")]
    if not paths:
        return "No Battle.net client log found.\n"
    lines = (_tail(paths[0]) or b"").decode("utf-8", errors="replace").splitlines()
    start = next((i for i, l in enumerate(lines) if "--exec=" in l), None)
    if start is None:
        return "No --exec command in the newest client log.\n"
    out = [l.strip()[:MAX_LINE_CHARS] for l in lines[start:] if "@" not in l and not _NOT_INSTALLED.search(l)]
    return "\n".join(out[:MAX_EXEC_LINES]) + "\n"


_SENSITIVE = re.compile(r"token|account|mail|name|user|pass|secret|battletag|cookie|session|key|id$", re.I)


def _simple_settings(node, prefix=""):
    """Flat 'path: value' lines for plain on/off, number and short-word settings only."""
    lines = []
    if not isinstance(node, dict):
        return lines
    for key, value in node.items():
        if isinstance(value, dict):
            lines += _simple_settings(value, f"{prefix}{key}.")
        elif _SENSITIVE.search(str(key)):
            continue
        elif isinstance(value, (bool, int, float)) or (
                isinstance(value, str) and len(value) <= 12 and "@" not in value):
            lines.append(f"{prefix}{key}: {value}")
    return lines


def config_settings_text(roots: list) -> str:
    """Battle.net's own simple settings (never names, emails or tokens), to find the window options."""
    paths = []
    for root in roots:
        paths += glob.glob(os.path.join(root, "*/pfx/drive_c/users/*/AppData/Roaming/Battle.net/Battle.net.config"))
    if not paths:
        return "No Battle.net.config found.\n"
    try:
        with open(max(paths, key=os.path.getmtime), encoding="utf-8", errors="replace") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return "Battle.net.config could not be read.\n"
    return "\n".join(_simple_settings(data)) + "\n"


PRODUCT_KEYWORDS = ("productcode", "uniqueid", "gameresource created", "product modified",
                    "unbound entity", "selecting game family")
MAX_PRODUCT_LINES = 250


def client_log_text(roots: list, keywords=LOG_KEYWORDS, max_lines: int = MAX_LOG_LINES) -> str:
    """Only the log lines that match the keywords, without lines that could hold an email
    address, and with each message kept once. The rest of the client's log is left out."""
    paths = _client_log_paths(roots)
    if not paths:
        return "No Battle.net client logs found.\n"
    out = []
    seen = set()
    for path in paths:
        out.append(f"=== {os.path.basename(path)}")
        data = _tail(path)
        for line in (data or b"").decode("utf-8", errors="replace").splitlines():
            low = line.lower()
            if "@" in line or not any(k in low for k in keywords):
                continue
            if _NOT_INSTALLED.search(line):
                continue  # hundreds of "Install ... New" lines for games that aren't installed
            message = line.split(None, 3)[-1]  # the text after the date and time
            if message in seen:
                continue
            seen.add(message)
            out.append(line.strip()[:MAX_LINE_CHARS])
            if len(out) >= max_lines:
                return "\n".join(out) + "\n"
    return "\n".join(out) + "\n"


MAX_OPERATION_LOG_BYTES = 4_000
OPERATION_LOGS = 3


def agent_state_text(agent_dir: str) -> str:
    """What Battle.net's Agent says about downloads and patches: .patch.result and the newest
    Operations logs (lines with an '@' are dropped in case they hold an email address)."""
    out = []
    data = _tail(os.path.join(agent_dir, ".patch.result"), 500)
    if data is None:
        out.append("== no .patch.result file")
    else:
        out.append("== .patch.result")
        out.append(data.decode("utf-8", errors="replace").strip())
    logs = glob.glob(os.path.join(agent_dir, "Agent.*", "Logs", "Operations-*.log"))
    logs.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    for path in logs[:OPERATION_LOGS]:
        out.append(f"== {os.path.relpath(path, agent_dir).replace(os.sep, '/')}")
        text = (_tail(path, MAX_OPERATION_LOG_BYTES) or b"").decode("utf-8", errors="replace")
        out.extend(ln for ln in text.splitlines() if "@" not in ln)
    return "\n".join(out) + "\n"


def collect_sample(roots: list, out_zip: str, proc_root: str = "/proc", extra_files=None,
                   extra_text=None) -> dict:
    """extra_files maps a name inside the zip to a file path (missing files are skipped).
    extra_text maps a name inside the zip to text to store."""
    dbs = find_product_dbs(roots)
    if not dbs:
        return {"ok": False, "path": None,
                "message": "Could not find Battle.net's product.db. Open Battle.net once, then try again."}
    try:
        with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as z:
            for i, db in enumerate(dbs, start=1):
                folder = TOP if len(dbs) == 1 else f"{TOP}/install-{i}"
                z.write(db, f"{folder}/product.db")
                z.writestr(f"{folder}/agent-files.txt", _file_list(os.path.dirname(db)))
                z.writestr(f"{folder}/agent-state.txt", agent_state_text(os.path.dirname(db)))
            cmds = procs.matching_cmdlines(PROCESS_PATTERNS, proc_root)
            z.writestr(f"{TOP}/processes.txt", "\n".join(cmds) + "\n")
            z.writestr(f"{TOP}/client-log-launch-lines.txt", client_log_text(roots))
            z.writestr(f"{TOP}/client-log-after-exec.txt", exec_window_text(roots))
            z.writestr(f"{TOP}/battlenet-settings.txt", config_settings_text(roots))
            z.writestr(f"{TOP}/client-log-products.txt",
                       client_log_text(roots, PRODUCT_KEYWORDS, MAX_PRODUCT_LINES))
            for name, text in (extra_text or {}).items():
                z.writestr(f"{TOP}/{name}", text)
            for name, path in (extra_files or {}).items():
                data = _tail(path)
                if data is not None:
                    z.writestr(f"{TOP}/{name}", data)
    except OSError as e:
        return {"ok": False, "path": None, "message": f"Could not write the sample: {e}"}
    return {"ok": True, "path": out_zip, "message": f"Saved {out_zip}"}


def copy_to_sync_folder(zip_path: str, folders: list):
    """Copy the sample into the first folder that exists (for example a Syncthing folder).
    Returns the new path, or None if there's no such folder or the copy fails."""
    import shutil
    for folder in folders:
        if os.path.isdir(folder):
            dest = os.path.join(folder, os.path.basename(zip_path))
            try:
                shutil.copyfile(zip_path, dest)
            except OSError:
                return None
            return dest
    return None
