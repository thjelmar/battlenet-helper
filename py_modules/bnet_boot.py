"""Lets the plugin run a newer, saved copy of its own Python code.

Decky's plugin folder belongs to root, so the plugin can't change it. Instead,
updates are saved in a folder the plugin can write to (the "overlay"):

    overlay/<build>/py_modules/...   the new code
    overlay/<build>/.ok              written last, so a half-saved copy is ignored
    overlay/current.json             {"build": <build>} points at the copy to use
    overlay/bad-<build>              marks a copy that failed to load

This file stays outside the `bnet` package on purpose. It's loaded from the
installed folder before anything is replaced, so an update can't break it.
"""
import json
import os
import sys


def _current(overlay_dir: str) -> int:
    try:
        with open(os.path.join(overlay_dir, "current.json"), encoding="utf-8") as f:
            return int(json.load(f)["build"])
    except (OSError, ValueError, KeyError, TypeError):
        return 0


def read_build(plugin_dir: str) -> int:
    """The build number of the installed copy (its version.json), or 0."""
    try:
        with open(os.path.join(plugin_dir, "version.json"), encoding="utf-8") as f:
            return int(json.load(f)["build"])
    except (OSError, ValueError, KeyError, TypeError):
        return 0


def overlay_build(overlay_dir) -> int:
    """The build of the saved copy that is safe to use, or 0."""
    if not overlay_dir:
        return 0
    build = _current(overlay_dir)
    if not build:
        return 0
    if not os.path.isfile(os.path.join(overlay_dir, str(build), ".ok")):
        return 0
    if os.path.exists(os.path.join(overlay_dir, f"bad-{build}")):
        return 0
    return build


def overlay_path(overlay_dir: str, build: int) -> str:
    return os.path.join(overlay_dir, str(build), "py_modules")


def activate(overlay_dir, bundled_build: int) -> int:
    """Put the saved copy first on the import path if it's newer than the installed one.
    Call this before importing `bnet`. Returns the build now in use from the overlay, or 0."""
    build = overlay_build(overlay_dir)
    if build and build > bundled_build:
        sys.path.insert(0, overlay_path(overlay_dir, build))
        return build
    return 0


def deactivate(overlay_dir) -> None:
    """Stop using the saved copy (it failed to load): forget it and mark it bad."""
    build = overlay_build(overlay_dir)
    if not build:
        return
    path = overlay_path(overlay_dir, build)
    sys.path[:] = [p for p in sys.path if p != path]
    for name in [n for n in sys.modules if n == "bnet" or n.startswith("bnet.")]:
        del sys.modules[name]
    try:
        with open(os.path.join(overlay_dir, f"bad-{build}"), "w", encoding="utf-8") as f:
            f.write("failed to load\n")
    except OSError:
        pass
