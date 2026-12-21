import json
import sys

import bnet_boot


def make_overlay(tmp_path, build, ok=True):
    root = tmp_path / "overlay"
    (root / str(build) / "py_modules" / "bnet").mkdir(parents=True)
    if ok:
        (root / str(build) / ".ok").write_text("")
    (root / "current.json").write_text(json.dumps({"build": build}))
    return root


def test_no_overlay_means_build_zero(tmp_path):
    assert bnet_boot.overlay_build(str(tmp_path / "nothing")) == 0


def test_overlay_build_reads_the_pointer(tmp_path):
    assert bnet_boot.overlay_build(str(make_overlay(tmp_path, 7))) == 7


def test_overlay_without_ok_marker_or_marked_bad_is_ignored(tmp_path):
    assert bnet_boot.overlay_build(str(make_overlay(tmp_path, 7, ok=False))) == 0
    root = make_overlay(tmp_path / "b", 8)
    (root / "bad-8").write_text("")
    assert bnet_boot.overlay_build(str(root)) == 0


def test_corrupt_pointer_is_ignored(tmp_path):
    root = tmp_path / "overlay"
    root.mkdir()
    (root / "current.json").write_text("{not json")
    assert bnet_boot.overlay_build(str(root)) == 0


def test_activate_puts_a_newer_overlay_first_on_the_path(tmp_path):
    root = make_overlay(tmp_path, 9)
    path = str(root / "9" / "py_modules")
    try:
        assert bnet_boot.activate(str(root), bundled_build=5) == 9
        assert sys.path[0] == path
    finally:
        if path in sys.path:
            sys.path.remove(path)


def test_activate_keeps_the_installed_copy_when_it_is_as_new(tmp_path):
    root = make_overlay(tmp_path, 9)
    assert bnet_boot.activate(str(root), bundled_build=9) == 0
    assert str(root / "9" / "py_modules") not in sys.path


def test_deactivate_removes_the_path_forgets_modules_and_marks_the_build_bad(tmp_path):
    root = make_overlay(tmp_path, 9)
    path = str(root / "9" / "py_modules")
    bnet_boot.activate(str(root), bundled_build=5)
    sys.modules["bnet"] = object()
    sys.modules["bnet.fake"] = object()
    bnet_boot.deactivate(str(root))
    assert path not in sys.path
    assert "bnet" not in sys.modules and "bnet.fake" not in sys.modules
    assert bnet_boot.overlay_build(str(root)) == 0


def test_reload_switches_to_a_newer_saved_copy_and_forgets_loaded_modules(tmp_path):
    root = make_overlay(tmp_path, 5)
    old_path = str(root / "5" / "py_modules")
    new_dir = root / "6" / "py_modules" / "bnet"
    new_dir.mkdir(parents=True)
    (root / "6" / ".ok").write_text("")
    try:
        assert bnet_boot.activate(str(root), bundled_build=1) == 5
        sys.modules["bnet"] = object()
        sys.modules["bnet.service"] = object()
        (root / "current.json").write_text(json.dumps({"build": 6}))
        assert bnet_boot.reload(str(root), bundled_build=1) == 6
        assert sys.path[0] == str(root / "6" / "py_modules")
        assert old_path not in sys.path
        assert "bnet" not in sys.modules and "bnet.service" not in sys.modules
        assert bnet_boot.running_build(str(tmp_path)) == 6
    finally:
        sys.path[:] = [p for p in sys.path if not p.startswith(str(root))]
        bnet_boot._active_build = 0


def test_running_build_is_the_installed_build_until_an_overlay_is_activated(tmp_path):
    plugin = tmp_path / "plugin"
    plugin.mkdir()
    (plugin / "version.json").write_text(json.dumps({"build": 3}))
    bnet_boot._active_build = 0
    assert bnet_boot.running_build(str(plugin)) == 3


def test_deactivate_clears_the_running_overlay_build(tmp_path):
    root = make_overlay(tmp_path, 9)
    bnet_boot.activate(str(root), bundled_build=5)
    bnet_boot.deactivate(str(root))
    assert bnet_boot._active_build == 0
