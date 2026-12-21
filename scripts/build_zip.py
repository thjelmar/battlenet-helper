"""Build release/Battle.net-Helper.zip, the file Decky's "Install Plugin from ZIP" reads.

Run `pnpm build` first so dist/index.js is current. The zip holds one top-level
folder, "Battle.net Helper", with only the files the plugin needs on the Deck.
"""
import os
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLDER = "Battle.net Helper"
FILES = ["main.py", "plugin.json", "package.json", "LICENSE", "README.md", "dist/index.js"]
TREES = ["py_modules"]


def entries():
    for f in FILES:
        yield f
    for tree in TREES:
        for dirpath, dirnames, filenames in os.walk(os.path.join(ROOT, tree)):
            dirnames[:] = [d for d in dirnames if d != "__pycache__"]
            for name in filenames:
                yield os.path.relpath(os.path.join(dirpath, name), ROOT).replace(os.sep, "/")


def main():
    out_dir = os.path.join(ROOT, "release")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "Battle.net-Helper.zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in entries():
            z.write(os.path.join(ROOT, rel), f"{FOLDER}/{rel}")
    print(out)


if __name__ == "__main__":
    main()
