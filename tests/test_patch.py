from bnet.games import WOW
from bnet.patch import is_downloading, patch_state


def test_unknown_until_a_signal_is_found(tmp_path):
    assert patch_state(WOW, str(tmp_path)) == "unknown"


def test_missing_data_dir_is_unknown_and_not_downloading():
    assert patch_state(WOW, "/does/not/exist") == "unknown"
    assert is_downloading("/does/not/exist") is False
