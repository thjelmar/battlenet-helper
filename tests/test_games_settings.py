import json

from bnet.games import WOW, Game, all_games
from bnet.settings import Settings, load_settings, save_settings


def test_defaults_when_file_missing(tmp_path):
    assert load_settings(str(tmp_path / "none.json")).auto_close_launcher is True


def test_corrupted_file_returns_defaults_and_rewrites(tmp_path):
    p = tmp_path / "s.json"
    p.write_text("{bad")
    s = load_settings(str(p))
    assert s == Settings()
    json.loads(p.read_text())


def test_roundtrip(tmp_path):
    p = str(tmp_path / "s.json")
    s = Settings(auto_close_launcher=False, battlenet_launch_command="x y",
                 custom_games=[{"name": "D4", "product_code": "fenris", "process_name": "Diablo IV.exe"}])
    save_settings(p, s)
    assert load_settings(p) == s


def test_all_games_starts_with_wow():
    assert all_games(Settings())[0] == WOW
    assert WOW == Game("World of Warcraft", "wow", ["Wow.exe"])


def test_invalid_custom_game_is_skipped():
    s = Settings(custom_games=[{"name": "Bad", "process_name": "x.exe"}])
    assert all_games(s) == [WOW]


def test_valid_custom_game_is_added():
    s = Settings(custom_games=[{"name": "D4", "product_code": "fenris", "process_name": "Diablo IV.exe"}])
    assert all_games(s)[1] == Game("D4", "fenris", ["Diablo IV.exe"])
