import os


from bnet.detect import Detector, parse_product_db
from bnet.games import WOW, all_games
from bnet.settings import Settings


def varint(n):
    out = b""
    while True:
        b = n & 0x7F
        n >>= 7
        out += bytes([b | (0x80 if n else 0)])
        if not n:
            return out


def ld(field, payload):
    if isinstance(payload, str):
        payload = payload.encode()
    return varint(field << 3 | 2) + varint(len(payload)) + payload


def product(uid, code, path, sub=""):
    settings = ld(1, path) + ld(2, "us")
    if sub:
        settings += ld(13, sub)
    return ld(1, ld(1, uid) + ld(2, code) + ld(3, settings))


def build_db(*products):
    return b"".join(products)


SAMPLE = build_db(
    product("agent", "agent", "C:/ProgramData/Battle.net/Agent"),
    product("battle.net", "bna", "C:/Program Files (x86)/Battle.net"),
    product("fenris", "fenris", "C:/Program Files (x86)/Diablo IV"),
    product("hs_beta", "hsb", "C:/Program Files (x86)/Hearthstone"),
    product("wowf", "wowf", "C:/Program Files (x86)/World of Warcraft", "_forever_"),
    product("bdko", "bdko", "C:/ProgramData/Battle.net/bdk"),
)


def test_lists_games_and_skips_non_games():
    assert [g.product_code for g in parse_product_db(SAMPLE)] == ["fenris", "hs_beta", "wowf"]


def test_known_names_and_process_names():
    games = {g.product_code: g for g in parse_product_db(SAMPLE)}
    assert games["fenris"].name == "Diablo IV"
    assert games["fenris"].process_names == ["Diablo IV.exe"]
    assert games["hs_beta"].name == "Hearthstone"


def test_wow_family_is_matched_by_uid_argument():
    games = {g.product_code: g for g in parse_product_db(SAMPLE)}
    assert games["wowf"].process_names == ["-uid wowf "]


def test_wowf_is_named_world_of_warcraft_forever():
    games = {g.product_code: g for g in parse_product_db(SAMPLE)}
    assert games["wowf"].name == "World of Warcraft: Forever"


def test_unknown_uid_uses_uid_as_name_and_no_process_names():
    g = parse_product_db(build_db(product("zzz", "zzz", "C:/x")))[0]
    assert g.name == "zzz" and g.process_names == []


def test_garbage_and_truncated_data_return_empty():
    assert parse_product_db(b"\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff") == []
    assert parse_product_db(SAMPLE[:25]) == []
    assert parse_product_db(b"") == []


def test_detected_games_replace_builtin_wow():
    detected = parse_product_db(SAMPLE)
    codes = [g.product_code for g in all_games(Settings(), detected)]
    assert codes == ["fenris", "hs_beta", "wowf"]
    assert all_games(Settings(), []) == [WOW]
    assert all_games(Settings(), None) == [WOW]


def make_prefix(tmp_path, content=SAMPLE):
    agent = (tmp_path / "Steam" / "steamapps" / "compatdata" / "NonSteamLaunchers" / "pfx"
             / "drive_c" / "ProgramData" / "Battle.net" / "Agent")
    agent.mkdir(parents=True)
    db = agent / "product.db"
    db.write_bytes(content)
    return db


def test_detector_finds_and_reads_db(tmp_path):
    db = make_prefix(tmp_path)
    d = Detector([str(tmp_path / "Steam" / "steamapps" / "compatdata")])
    assert [g.product_code for g in d.games()] == ["fenris", "hs_beta", "wowf"]
    assert d.db_path == str(db)


def test_detector_rereads_when_file_changes(tmp_path):
    db = make_prefix(tmp_path)
    d = Detector([str(tmp_path / "Steam" / "steamapps" / "compatdata")])
    assert len(d.games()) == 3
    db.write_bytes(build_db(product("fenris", "fenris", "C:/x")))
    os.utime(db, (1, 99999999))
    assert [g.product_code for g in d.games()] == ["fenris"]


def test_detector_without_db_returns_empty(tmp_path):
    d = Detector([str(tmp_path / "nothing")])
    assert d.games() == [] and d.db_path is None



def test_wowf_is_sent_to_battlenet_by_its_product_code():
    from bnet.detect import _make_game
    g = _make_game("wowf")
    assert g.product_code == "wowf" and g.launch_code == "WoWF"
    assert _make_game("fenris").launch_code == "Fen"  # Diablo IV
    assert _make_game("hs_beta").launch_code == "WTCG"  # Hearthstone
    assert _make_game("wow_classic_anniversary").launch_code == "WoWC"
    assert _make_game("something_new").launch_code == "something_new"  # unknown: send the uid


def test_games_with_unconfirmed_codes_get_alternatives_to_try():
    from bnet.detect import _make_game
    g = _make_game("hs_beta")
    assert g.launch_codes[0] == "WTCG" and len(g.launch_codes) > 1
    assert _make_game("wow_classic_anniversary").launch_codes == ["WoWC"]  # parked: no code starts it
    assert _make_game("wowf").launch_codes == ["WoWF"]
