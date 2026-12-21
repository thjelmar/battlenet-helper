"""Check for and install a newer copy of this plugin.

The plugin downloads only from ALLOWED_PREFIX (this project's GitHub repo),
checks the download against a SHA-256 checksum and accepts only files inside the
"Battle.net Helper" folder. Decky's plugin folder belongs to root, so the new
Python code is saved in an "overlay" folder instead (see bnet_boot.py) and is
used once the plugin reloads it (main.py's apply_update). Files Decky loads from its
own folder (main.py, the panel, bnet_boot.py) can't be replaced this way, and new
Python code may depend on them, so an update that changes any of them is refused
and has to be installed by hand.
Nothing here raises: problems come back as {"ok": False, "message": ...}.
"""
import hashlib
import io
import json
import os
import ssl
import urllib.request
import shutil
import zipfile

import bnet_boot

ALLOWED_PREFIX = "https://raw.githubusercontent.com/thjelmar/battlenet-helper/main/"
LATEST_URL = ALLOWED_PREFIX + "release/latest.json"
FOLDER = "Battle.net Helper"
REQUIRED = ("main.py", "plugin.json", "version.json")
# Files a saved update can't replace: Decky loads them from its own folder. New Python code may
# depend on them, so an update that changes any of them has to be installed by hand.
OUTSIDE_FILES = ("main.py", "plugin.json", "dist/index.js", "py_modules/bnet_boot.py")
MAX_BYTES = 20_000_000


# Where Linux systems keep their trusted certificates. Decky's own Python
# doesn't know these places, so it fails with CERTIFICATE_VERIFY_FAILED.
CA_BUNDLES = [
    "/etc/ssl/certs/ca-certificates.crt",
    "/etc/ca-certificates/extracted/tls-ca-bundle.pem",
    "/etc/pki/tls/certs/ca-bundle.crt",
    "/etc/ssl/cert.pem",
]


def ca_file(candidates=CA_BUNDLES):
    return next((p for p in candidates if os.path.isfile(p)), None)


def _http_get(url: str, timeout: int = 20) -> bytes:
    if not url.startswith("https://"):
        raise ValueError("only https downloads are allowed")
    # Always verifies the server's certificate; only the list of trusted ones changes.
    context = ssl.create_default_context(cafile=ca_file())
    with urllib.request.urlopen(url, timeout=timeout, context=context) as r:
        return r.read(MAX_BYTES + 1)


def installed_build(plugin_dir: str) -> int:
    try:
        with open(os.path.join(plugin_dir, "version.json"), encoding="utf-8") as f:
            return int(json.load(f)["build"])
    except (OSError, ValueError, KeyError, TypeError):
        return 0


def effective_build(plugin_dir: str, overlay_dir) -> int:
    """The newest build whose Python code is in use: the installed one or a saved update."""
    return max(installed_build(plugin_dir), bnet_boot.overlay_build(overlay_dir))


def check(plugin_dir: str, overlay_dir, get=_http_get, url: str = LATEST_URL) -> dict:
    installed = effective_build(plugin_dir, overlay_dir)
    try:
        info = json.loads(get(url))
        latest = int(info["build"])
    except Exception as e:
        return {"ok": False, "installed": installed, "latest": None, "update_available": False,
                "message": f"Could not check for updates: {e}", "info": None}
    available = latest > installed
    return {"ok": True, "installed": installed, "latest": latest, "update_available": available,
            "message": "An update is available." if available else "You're up to date.", "info": info}


def _fail(message: str) -> dict:
    return {"ok": False, "message": message}


def _checked_names(z: zipfile.ZipFile, build: int):
    """The files in the update, or raises ValueError if the zip isn't what we expect."""
    names = []
    total = 0
    for info in z.infolist():
        name = info.filename
        parts = name.split("/")
        if name.startswith("/") or ".." in parts or not name.startswith(FOLDER + "/"):
            raise ValueError(f"unexpected file in the update: {name}")
        total += info.file_size
        if not name.endswith("/"):
            names.append(name)
    if total > MAX_BYTES:
        raise ValueError("the update is too large")
    for required in REQUIRED:
        if f"{FOLDER}/{required}" not in names:
            raise ValueError(f"the update is missing {required}")
    if f"{FOLDER}/py_modules/bnet/service.py" not in names:
        raise ValueError("the update is missing the plugin's Python code")
    if int(json.loads(z.read(f"{FOLDER}/version.json"))["build"]) != build:
        raise ValueError("the update's version doesn't match what was announced")
    return names


def _can_write(path) -> bool:
    if not path:
        return False
    try:
        os.makedirs(path, exist_ok=True)
    except OSError:
        return False
    return os.access(path, os.W_OK)


def _changed_outside_overlay(z: zipfile.ZipFile, plugin_dir: str) -> list:
    """Files that an overlay can't replace but that this update changes."""
    changed = []
    for rel in OUTSIDE_FILES:
        try:
            new = z.read(f"{FOLDER}/{rel}")
        except KeyError:
            continue
        try:
            with open(os.path.join(plugin_dir, *rel.split("/")), "rb") as f:
                old = f.read()
        except OSError:
            old = None
        if new != old:
            changed.append(rel)
    return changed


def _save_overlay(z: zipfile.ZipFile, names: list, overlay_dir: str, build: int) -> None:
    staging = os.path.join(overlay_dir, f"staging-{build}")
    shutil.rmtree(staging, ignore_errors=True)
    try:
        for name in names:
            if not name.startswith(f"{FOLDER}/py_modules/"):
                continue
            dest = os.path.join(staging, *name[len(FOLDER) + 1:].split("/"))
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "wb") as f:
                f.write(z.read(name))
        with open(os.path.join(staging, ".ok"), "w", encoding="utf-8") as f:
            f.write("")
        target = os.path.join(overlay_dir, str(build))
        shutil.rmtree(target, ignore_errors=True)
        os.replace(staging, target)
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    pointer = os.path.join(overlay_dir, "current.json")
    with open(pointer + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"build": build}, f)
    os.replace(pointer + ".tmp", pointer)


def _prune(overlay_dir: str, keep: set) -> None:
    """Remove saved copies other than the ones to keep (only folders named by build number)."""
    for entry in os.listdir(overlay_dir):
        if entry.isdigit() and int(entry) not in keep:
            shutil.rmtree(os.path.join(overlay_dir, entry), ignore_errors=True)


def install(plugin_dir: str, overlay_dir: str, get=_http_get, url: str = LATEST_URL,
            writable=_can_write) -> dict:
    result = check(plugin_dir, overlay_dir, get, url)
    if not result["ok"]:
        return _fail(result["message"])
    if not result["update_available"]:
        return {"ok": True, "message": "You're up to date. Nothing to install."}
    info = result["info"]
    zip_url = str(info.get("url", ""))
    if not zip_url.startswith(ALLOWED_PREFIX):
        return _fail("The update points somewhere unexpected, so I didn't download it.")
    if not writable(overlay_dir):
        return _fail("This plugin has nowhere it can save an update. "
                     "Install the new ZIP by hand (Decky settings, Developer, Install Plugin from ZIP).")
    try:
        data = get(zip_url)
        if hashlib.sha256(data).hexdigest() != str(info.get("sha256", "")).lower():
            return _fail("The download did not match its checksum, so I didn't install it.")
        build = int(info["build"])
        previous = bnet_boot.overlay_build(overlay_dir)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = _checked_names(z, build)
            changed = _changed_outside_overlay(z, plugin_dir)
            if changed:
                return _fail(f"This update changes {', '.join(changed)}, which a panel update can't "
                             "replace. Install the new ZIP by hand (Decky settings, Developer, "
                             "Install Plugin from ZIP).")
            _save_overlay(z, names, overlay_dir, build)
        _prune(overlay_dir, {build, previous})
    except Exception as e:
        return _fail(f"Could not install the update: {e}")
    return {"ok": True, "message": f"Updated to build {build}. Press Apply update to start using it."}
