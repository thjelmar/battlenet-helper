import hashlib
import io
import json
import os
import zipfile

from bnet.updater import ALLOWED_PREFIX, check, effective_build, installed_build, install

FOLDER = "Battle.net Helper"
LATEST_URL = "https://example.invalid/latest.json"
ZIP_URL = ALLOWED_PREFIX + "release/Battle.net-Helper.zip"


def make_zip(build=2, extra=None, names=None, drop=()):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        files = {
            f"{FOLDER}/main.py": "print('new')",
            f"{FOLDER}/plugin.json": "{}",
            f"{FOLDER}/version.json": json.dumps({"build": build}),
            f"{FOLDER}/dist/index.js": "panel",
            f"{FOLDER}/py_modules/bnet/service.py": "x = 2",
            f"{FOLDER}/py_modules/bnet/updater.py": "y = 2",
        }
        files.update(extra or {})
        for name in drop:
            files.pop(f"{FOLDER}/{name}", None)
        for name, text in files.items():
            z.writestr(name, text)
        for name in names or []:
            z.writestr(name, "bad")
    return buf.getvalue()


def fake_get(zip_bytes, build=2, url=ZIP_URL, sha=None):
    latest = {"build": build, "url": url, "sha256": sha or hashlib.sha256(zip_bytes).hexdigest()}
    calls = []

    def get(u):
        calls.append(u)
        return json.dumps(latest).encode() if u == LATEST_URL else zip_bytes

    get.calls = calls
    return get


def make_plugin(tmp_path, build=1, main="print('old')", panel="panel"):
    d = tmp_path / "plugin"
    d.mkdir()
    (d / "version.json").write_text(json.dumps({"build": build}))
    (d / "main.py").write_text(main)
    (d / "plugin.json").write_text("{}")
    (d / "dist").mkdir()
    (d / "dist" / "index.js").write_text(panel)
    return d


def make_overlay_dir(tmp_path, *builds, current=None):
    root = tmp_path / "overlay"
    root.mkdir(exist_ok=True)
    for b in builds:
        (root / str(b) / "py_modules" / "bnet").mkdir(parents=True)
        (root / str(b) / ".ok").write_text("")
    if current is not None:
        (root / "current.json").write_text(json.dumps({"build": current}))
    return root


def test_installed_build_reads_the_file_or_zero(tmp_path):
    assert installed_build(str(make_plugin(tmp_path, 7))) == 7
    assert installed_build(str(tmp_path / "nothing")) == 0


def test_effective_build_is_the_newer_of_installed_and_overlay(tmp_path):
    d = make_plugin(tmp_path, 3)
    overlay = make_overlay_dir(tmp_path, 5, current=5)
    assert effective_build(str(d), str(overlay)) == 5
    assert effective_build(str(d), str(tmp_path / "none")) == 3
    assert effective_build(str(d), None) == 3
    (overlay / "bad-5").write_text("")
    assert effective_build(str(d), str(overlay)) == 3


def test_check_reports_an_available_update(tmp_path):
    d = make_plugin(tmp_path, 1)
    r = check(str(d), None, get=fake_get(make_zip(2)), url=LATEST_URL)
    assert r["ok"] and r["update_available"] and r["installed"] == 1 and r["latest"] == 2


def test_check_counts_an_installed_overlay_as_current(tmp_path):
    d = make_plugin(tmp_path, 1)
    overlay = make_overlay_dir(tmp_path, 2, current=2)
    r = check(str(d), str(overlay), get=fake_get(make_zip(2)), url=LATEST_URL)
    assert r["ok"] and not r["update_available"] and r["installed"] == 2


def test_check_reports_a_network_failure_without_raising(tmp_path):
    def boom(url):
        raise OSError("no network")

    r = check(str(make_plugin(tmp_path)), None, get=boom, url=LATEST_URL)
    assert r["ok"] is False and "no network" in r["message"]


def test_install_saves_python_files_to_the_overlay_and_leaves_the_plugin_folder_alone(tmp_path):
    d = make_plugin(tmp_path, 1, main="print('new')")
    overlay = tmp_path / "overlay"
    r = install(str(d), str(overlay), get=fake_get(make_zip(2)), url=LATEST_URL)
    assert r["ok"], r
    assert (overlay / "2" / "py_modules" / "bnet" / "service.py").read_text() == "x = 2"
    assert (overlay / "2" / ".ok").exists()
    assert json.loads((overlay / "current.json").read_text()) == {"build": 2}
    assert (d / "main.py").read_text() == "print('new')"  # untouched
    assert installed_build(str(d)) == 1
    assert not list(overlay.glob("staging-*"))
    assert effective_build(str(d), str(overlay)) == 2


def test_install_refuses_an_update_that_changes_files_it_cannot_replace(tmp_path):
    d = make_plugin(tmp_path, 1)  # main.py differs from the update's
    overlay = tmp_path / "overlay"
    r = install(str(d), str(overlay), get=fake_get(make_zip(2)), url=LATEST_URL)
    assert not r["ok"] and "by hand" in r["message"] and "main.py" in r["message"]
    assert not (overlay / "current.json").exists() and not (overlay / "2").exists()


def test_install_refuses_when_the_loader_file_would_change(tmp_path):
    d = make_plugin(tmp_path, 1, main="print('new')")
    (d / "py_modules").mkdir()
    (d / "py_modules" / "bnet_boot.py").write_text("old loader")
    zip_bytes = make_zip(2, extra={f"{FOLDER}/py_modules/bnet_boot.py": "new loader"})
    r = install(str(d), str(tmp_path / "overlay"), get=fake_get(zip_bytes), url=LATEST_URL)
    assert not r["ok"] and "bnet_boot.py" in r["message"]


def test_install_has_no_by_hand_note_when_only_python_modules_changed(tmp_path):
    d = make_plugin(tmp_path, 1, main="print('new')", panel="panel")
    r = install(str(d), str(tmp_path / "overlay"), get=fake_get(make_zip(2)), url=LATEST_URL)
    assert r["ok"] and "by hand" not in r["message"] and "Apply update" in r["message"]


def test_install_does_nothing_when_up_to_date(tmp_path):
    d = make_plugin(tmp_path, 2)
    get = fake_get(make_zip(2))
    r = install(str(d), str(tmp_path / "overlay"), get=get, url=LATEST_URL)
    assert r["ok"] and "up to date" in r["message"].lower()
    assert get.calls == [LATEST_URL]  # never downloaded the zip


def test_install_rejects_a_bad_checksum(tmp_path):
    d = make_plugin(tmp_path, 1)
    overlay = tmp_path / "overlay"
    r = install(str(d), str(overlay), get=fake_get(make_zip(2), sha="0" * 64), url=LATEST_URL)
    assert not r["ok"] and "checksum" in r["message"].lower()
    assert not (overlay / "current.json").exists()


def test_install_rejects_paths_outside_the_plugin_folder(tmp_path):
    d = make_plugin(tmp_path, 1)
    overlay = tmp_path / "overlay"
    for bad in (f"{FOLDER}/../evil.py", "/etc/evil.py", "other/evil.py"):
        r = install(str(d), str(overlay), get=fake_get(make_zip(2, names=[bad])), url=LATEST_URL)
        assert not r["ok"], bad
        assert not (overlay / "current.json").exists()


def test_install_rejects_a_zip_without_the_expected_files(tmp_path):
    d = make_plugin(tmp_path, 1)
    for missing in ("main.py", "py_modules/bnet/service.py"):
        r = install(str(d), str(tmp_path / "overlay"), get=fake_get(make_zip(2, drop=[missing])),
                    url=LATEST_URL)
        assert not r["ok"], missing


def test_install_rejects_a_download_address_outside_the_repo(tmp_path):
    d = make_plugin(tmp_path, 1)
    get = fake_get(make_zip(2), url="https://evil.example/x.zip")
    r = install(str(d), str(tmp_path / "overlay"), get=get, url=LATEST_URL)
    assert not r["ok"]
    assert get.calls == [LATEST_URL]


def test_install_explains_when_it_cannot_save_anywhere(tmp_path):
    d = make_plugin(tmp_path, 1)
    r = install(str(d), str(tmp_path / "overlay"), get=fake_get(make_zip(2)), url=LATEST_URL,
                writable=lambda p: False)
    assert not r["ok"] and "install the new zip by hand" in r["message"].lower()


def test_install_removes_builds_older_than_the_previous_one(tmp_path):
    d = make_plugin(tmp_path, 1, main="print('new')")
    overlay = make_overlay_dir(tmp_path, 1, 2, current=2)
    r = install(str(d), str(overlay), get=fake_get(make_zip(3), build=3), url=LATEST_URL)
    assert r["ok"], r
    assert not (overlay / "1").exists()
    assert (overlay / "2").exists() and (overlay / "3").exists()
    assert os.path.exists(overlay / "current.json")


def test_ca_file_picks_the_first_bundle_that_exists(tmp_path):
    from bnet.updater import ca_file
    a = tmp_path / "a.pem"
    b = tmp_path / "b.pem"
    b.write_text("x")
    assert ca_file([str(a), str(b)]) == str(b)
    assert ca_file([str(a)]) is None
