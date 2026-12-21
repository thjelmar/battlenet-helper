import hashlib
import io
import json
import zipfile

from bnet.updater import ALLOWED_PREFIX, check, installed_build, install

FOLDER = "Battle.net Helper"
LATEST_URL = "https://example.invalid/latest.json"
ZIP_URL = ALLOWED_PREFIX + "release/Battle.net-Helper.zip"


def make_zip(build=2, extra=None, names=None):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        files = {
            f"{FOLDER}/main.py": "print('new')",
            f"{FOLDER}/plugin.json": "{}",
            f"{FOLDER}/version.json": json.dumps({"build": build}),
            f"{FOLDER}/py_modules/bnet/x.py": "x = 2",
        }
        files.update(extra or {})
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


def make_plugin(tmp_path, build=1):
    d = tmp_path / "plugin"
    d.mkdir()
    (d / "version.json").write_text(json.dumps({"build": build}))
    (d / "main.py").write_text("print('old')")
    (d / "keep.txt").write_text("mine")
    return d


def test_installed_build_reads_the_file_or_zero(tmp_path):
    assert installed_build(str(make_plugin(tmp_path, 7))) == 7
    assert installed_build(str(tmp_path / "nothing")) == 0


def test_check_reports_an_available_update(tmp_path):
    d = make_plugin(tmp_path, 1)
    r = check(str(d), get=fake_get(make_zip(2)), url=LATEST_URL)
    assert r["ok"] and r["update_available"] and r["installed"] == 1 and r["latest"] == 2


def test_check_reports_up_to_date(tmp_path):
    d = make_plugin(tmp_path, 2)
    r = check(str(d), get=fake_get(make_zip(2)), url=LATEST_URL)
    assert r["ok"] and not r["update_available"]


def test_check_reports_a_network_failure_without_raising(tmp_path):
    def boom(url):
        raise OSError("no network")

    r = check(str(make_plugin(tmp_path)), get=boom, url=LATEST_URL)
    assert r["ok"] is False and "no network" in r["message"]


def test_install_replaces_files_and_keeps_others(tmp_path):
    d = make_plugin(tmp_path, 1)
    r = install(str(d), get=fake_get(make_zip(2)), url=LATEST_URL)
    assert r["ok"], r
    assert (d / "main.py").read_text() == "print('new')"
    assert (d / "py_modules" / "bnet" / "x.py").read_text() == "x = 2"
    assert installed_build(str(d)) == 2
    assert (d / "keep.txt").read_text() == "mine"
    assert not list(d.rglob("*.new"))


def test_install_does_nothing_when_up_to_date(tmp_path):
    d = make_plugin(tmp_path, 2)
    get = fake_get(make_zip(2))
    r = install(str(d), get=get, url=LATEST_URL)
    assert r["ok"] and "up to date" in r["message"].lower()
    assert get.calls == [LATEST_URL]  # never downloaded the zip


def test_install_rejects_a_bad_checksum(tmp_path):
    d = make_plugin(tmp_path, 1)
    r = install(str(d), get=fake_get(make_zip(2), sha="0" * 64), url=LATEST_URL)
    assert not r["ok"] and "checksum" in r["message"].lower()
    assert (d / "main.py").read_text() == "print('old')"


def test_install_rejects_paths_outside_the_plugin_folder(tmp_path):
    d = make_plugin(tmp_path, 1)
    for bad in (f"{FOLDER}/../evil.py", "/etc/evil.py", "other/evil.py"):
        r = install(str(d), get=fake_get(make_zip(2, names=[bad])), url=LATEST_URL)
        assert not r["ok"], bad
        assert (d / "main.py").read_text() == "print('old')"


def test_install_rejects_a_zip_without_the_expected_files(tmp_path):
    d = make_plugin(tmp_path, 1)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(f"{FOLDER}/readme.txt", "no main.py here")
    r = install(str(d), get=fake_get(buf.getvalue()), url=LATEST_URL)
    assert not r["ok"]


def test_install_rejects_a_download_address_outside_the_repo(tmp_path):
    d = make_plugin(tmp_path, 1)
    get = fake_get(make_zip(2), url="https://evil.example/x.zip")
    r = install(str(d), get=get, url=LATEST_URL)
    assert not r["ok"]
    assert get.calls == [LATEST_URL]


def test_install_explains_when_the_folder_is_read_only(tmp_path):
    d = make_plugin(tmp_path, 1)
    r = install(str(d), get=fake_get(make_zip(2)), url=LATEST_URL, writable=lambda p: False)
    assert not r["ok"] and "install the new zip by hand" in r["message"].lower()
    assert (d / "main.py").read_text() == "print('old')"


def test_ca_file_picks_the_first_bundle_that_exists(tmp_path):
    from bnet.updater import ca_file
    a = tmp_path / "a.pem"
    b = tmp_path / "b.pem"
    b.write_text("x")
    assert ca_file([str(a), str(b)]) == str(b)
    assert ca_file([str(a)]) is None
