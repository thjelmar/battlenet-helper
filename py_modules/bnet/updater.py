"""Check for and install a newer copy of this plugin.

The plugin downloads only from ALLOWED_PREFIX (this project's GitHub repo),
checks the download against a SHA-256 checksum, accepts only files inside the
"Battle.net Helper" folder, and stages every file before replacing any.
Decky keeps running the old code until it's restarted.
Nothing here raises: problems come back as {"ok": False, "message": ...}.
"""
import hashlib
import io
import json
import os
import ssl
import urllib.request
import zipfile

ALLOWED_PREFIX = "https://raw.githubusercontent.com/thjelmar/battlenet-helper/main/"
LATEST_URL = ALLOWED_PREFIX + "release/latest.json"
FOLDER = "Battle.net Helper"
REQUIRED = ("main.py", "plugin.json", "version.json")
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


def check(plugin_dir: str, get=_http_get, url: str = LATEST_URL) -> dict:
    installed = installed_build(plugin_dir)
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
    """The files to install, or raises ValueError if the zip isn't what we expect."""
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
    if int(json.loads(z.read(f"{FOLDER}/version.json"))["build"]) != build:
        raise ValueError("the update's version doesn't match what was announced")
    return names


def install(plugin_dir: str, get=_http_get, url: str = LATEST_URL,
            writable=lambda p: os.access(p, os.W_OK)) -> dict:
    result = check(plugin_dir, get, url)
    if not result["ok"]:
        return _fail(result["message"])
    if not result["update_available"]:
        return {"ok": True, "message": "You're up to date. Nothing to install."}
    info = result["info"]
    zip_url = str(info.get("url", ""))
    if not zip_url.startswith(ALLOWED_PREFIX):
        return _fail("The update points somewhere unexpected, so I didn't download it.")
    if not writable(plugin_dir):
        return _fail("This plugin can't change its own files here. "
                     "Install the new ZIP by hand (Decky settings, Developer, Install Plugin from ZIP).")
    try:
        data = get(zip_url)
        if hashlib.sha256(data).hexdigest() != str(info.get("sha256", "")).lower():
            return _fail("The download did not match its checksum, so I didn't install it.")
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = _checked_names(z, int(info["build"]))
            staged = []
            try:
                for name in names:
                    dest = os.path.join(plugin_dir, *name[len(FOLDER) + 1:].split("/"))
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    with open(dest + ".new", "wb") as f:
                        f.write(z.read(name))
                    staged.append(dest)
                for dest in staged:
                    os.replace(dest + ".new", dest)
            except Exception:
                for dest in staged:
                    try:
                        os.remove(dest + ".new")
                    except OSError:
                        pass
                raise
    except Exception as e:
        return _fail(f"Could not install the update: {e}")
    return {"ok": True, "message": f"Updated to build {result['latest']}. "
                                   "Restart your Steam Deck (or Decky Loader) to start using it."}
