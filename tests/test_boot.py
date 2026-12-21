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
