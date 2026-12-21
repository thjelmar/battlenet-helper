import pytest

from bnet.games import Game
from bnet.recipe import build_forward_command
from bnet.service import Deps, Service
from bnet.settings import Settings, load_settings, save_settings


class Handle:
    def __init__(self, code):
        self.code = code

    def poll(self):
        return self.code


class Fake:
    """Fake system: `running` holds process names that are 'running'."""

    def __init__(self, patch="unknown", downloading=False):
        self.running = set()
        self.exit_code = None  # what a just-started process reports
        self.started = []
        self.closed = []
        self.patch = patch
        self.downloading = downloading
        self.detected = []
        self.recipe = None
        self.shortcut = None

    def deps(self):
        return Deps(
            pids=lambda names: [1] if any(n in self.running for n in names) else [],
            start=self._start,
            close=self._close,
            patch=lambda game, d, running=False, game_running=False: self.patch,
            downloading=lambda d: self.downloading,
            sleep=lambda s: None,
            detect=lambda: list(self.detected),
            recipe=lambda: self.recipe,
            shortcut=lambda: self.shortcut,
        )

    def _start(self, cmd):
        self.started.append(cmd)
        return Handle(self.exit_code)

    def _close(self, game_names):
        self.closed.append(list(game_names))
        self.running.discard("Battle.net.exe")
        return 1


def make(tmp_path, fake=None, **settings):
    fake = fake or Fake()
    path = str(tmp_path / "settings.json")
    base = dict(battlenet_launch_command="/opt/bnet.sh")
    base.update(settings)
    save_settings(path, Settings(**base))
    return Service(path, str(tmp_path), fake.deps(), log_path=str(tmp_path / "launch.log"),
                   plugin_dir=str(tmp_path / "plugin")), fake


def test_launch_reports_early_failure_with_log_tail(tmp_path):
    svc, fake = make(tmp_path)
    (tmp_path / "launch.log").write_text("=== cmd\nline one\nwine: bad prefix\n")
    fake.exit_code = 1
    err = svc.launch_battlenet()
    assert "exited" in err and "code 1" in err
    assert "wine: bad prefix" in err


SHORTCUT = {"appid": 2569001334, "gameid": "11033776712943927296", "name": "Battle.net",
            "exe": "x", "launch_options": "", "starts_a_game": False}
RECIPE = {"entry": "/r/_v2-entry-point", "proton": "/t/GE-Proton10-3/proton",
          "exe": "/c/pfx/drive_c/Battle.net.exe", "compat": "/c", "steam_root": "/s"}
NO_SHORTCUT = "No Battle.net shortcut found in Steam. Add one, or enter a launch command in Settings."


def test_launch_battlenet_uses_the_steam_shortcut_when_found(tmp_path):
    svc, fake = make(tmp_path, battlenet_launch_command="")
    fake.shortcut = SHORTCUT
    assert svc.launch_battlenet() is None
    assert fake.started == [["steam", "steam://rungameid/11033776712943927296"]]


def test_typed_command_beats_the_steam_shortcut(tmp_path):
    svc, fake = make(tmp_path)
    fake.shortcut = SHORTCUT
    svc.launch_battlenet()
    assert fake.started == [["/opt/bnet.sh"]]


def test_play_waits_for_the_launcher_before_sending_the_game(tmp_path):
    svc, fake = make(tmp_path, battlenet_launch_command="")
    fake.shortcut = SHORTCUT
    fake.recipe = RECIPE
    fake.detected = [WOWF]
    sleeps = []

    def sleep(seconds):
        sleeps.append(seconds)
        if len(sleeps) == 4:  # Battle.net comes up after a few seconds
            fake.running.add("Battle.net.exe")

    svc.deps.sleep = sleep
    assert svc.play("wowf") is None
    assert fake.started[0][0] == "steam"
    assert fake.started[1] == build_forward_command(RECIPE, "wowf")


def test_play_gives_up_if_the_launcher_never_appears(tmp_path):
    svc, fake = make(tmp_path, battlenet_launch_command="")
    fake.shortcut = SHORTCUT
    fake.detected = [WOWF]
    err = svc.play("wowf")
    assert "did not start" in err
    assert len(fake.started) == 2  # the hidden start, then the normal one


def test_launch_ok_when_process_is_still_running(tmp_path):
    svc, fake = make(tmp_path)
    fake.exit_code = None
    assert svc.launch_battlenet() is None


def test_quick_clean_exit_is_not_an_error(tmp_path):
    svc, fake = make(tmp_path)
    fake.exit_code = 0
    assert svc.launch_battlenet() is None


def test_early_failure_without_a_log_still_gives_a_message(tmp_path):
    svc, fake = make(tmp_path)
    fake.exit_code = 2
    assert "code 2" in svc.launch_battlenet()


def test_play_starts_battlenet_then_game(tmp_path):
    svc, fake = make(tmp_path)
    svc.deps.sleep = lambda s: fake.running.add("Battle.net.exe")  # the launcher comes up
    assert svc.play("wow") is None
    assert fake.started == [["/opt/bnet.sh"], ["/opt/bnet.sh", "--exec=launch wow"]]


def test_play_with_launcher_already_running_only_starts_game(tmp_path):
    svc, fake = make(tmp_path)
    fake.running.add("Battle.net.exe")
    svc.play("wow")
    assert fake.started == [["/opt/bnet.sh", "--exec=launch wow"]]


def test_play_does_not_start_second_copy(tmp_path):
    svc, fake = make(tmp_path)
    fake.running.add("Wow.exe")
    assert svc.play("wow") is None
    assert fake.started == []


def test_play_unknown_product_returns_error(tmp_path):
    svc, fake = make(tmp_path)
    assert "unknown" in svc.play("nope").lower()
    assert fake.started == []


def test_missing_launch_command_returns_error_not_exception(tmp_path):
    svc, fake = make(tmp_path, battlenet_launch_command="")
    assert svc.play("wow") == NO_SHORTCUT
    assert svc.launch_battlenet() == NO_SHORTCUT
    assert svc.get_status()["error"] is None


def test_launch_failure_returns_error_not_exception(tmp_path):
    svc, fake = make(tmp_path, battlenet_launch_command="/nope")

    def boom(cmd):
        raise FileNotFoundError(cmd[0])

    svc.deps.start = boom
    assert "/nope" in svc.launch_battlenet()


def test_tick_closes_launcher_after_game_starts_when_auto_close_on(tmp_path):
    svc, fake = make(tmp_path)
    fake.running.update({"Battle.net.exe", "Wow.exe"})
    svc.tick()
    assert len(fake.closed) == 1
    assert "Wow.exe" in fake.closed[0]


def test_tick_closes_only_once_per_game_session(tmp_path):
    svc, fake = make(tmp_path)
    fake.running.update({"Battle.net.exe", "Wow.exe"})
    svc.tick()
    fake.running.add("Battle.net.exe")  # owner reopens launcher while playing
    svc.tick()
    assert len(fake.closed) == 1
    fake.running.discard("Wow.exe")
    svc.tick()  # game ended: reset
    fake.running.update({"Battle.net.exe", "Wow.exe"})
    svc.tick()
    assert len(fake.closed) == 2


def test_tick_waits_while_downloading(tmp_path):
    svc, fake = make(tmp_path, fake=Fake(downloading=True))
    fake.running.update({"Battle.net.exe", "Wow.exe"})
    svc.tick()
    assert fake.closed == []
    fake.downloading = False
    svc.tick()
    assert len(fake.closed) == 1


def test_tick_does_nothing_when_auto_close_off(tmp_path):
    svc, fake = make(tmp_path, auto_close_launcher=False)
    fake.running.update({"Battle.net.exe", "Wow.exe"})
    svc.tick()
    assert fake.closed == []


def test_tick_never_closes_when_game_not_running(tmp_path):
    svc, fake = make(tmp_path)
    fake.running.add("Battle.net.exe")
    svc.tick()
    assert fake.closed == []


def test_tick_after_restart_with_game_running_does_not_touch_game(tmp_path):
    svc, fake = make(tmp_path)  # fresh service, WoW already running, launcher gone
    fake.running.add("Wow.exe")
    svc.tick()
    assert fake.closed == [] and fake.started == []


def test_get_status_reports_patch_unknown_without_blocking(tmp_path):
    svc, fake = make(tmp_path)
    fake.running.add("Wow.exe")
    st = svc.get_status()
    assert st["launcher_running"] is False
    assert st["auto_close"] is True
    assert st["games"][0] == {
        "name": "World of Warcraft", "product_code": "wow",
        "running": True, "patch": "unknown", "custom": False,
    }
    assert svc.play("wow") is None


def test_set_auto_close_persists(tmp_path):
    svc, fake = make(tmp_path)
    svc.set_auto_close(False)
    assert load_settings(str(tmp_path / "settings.json")).auto_close_launcher is False


def test_add_game_appears_in_status(tmp_path):
    svc, fake = make(tmp_path)
    assert svc.add_game("Diablo IV", "fenris", "Diablo IV.exe") is None
    codes = [g["product_code"] for g in svc.get_status()["games"]]
    assert codes == ["wow", "fenris"]


def test_add_game_rejects_blank_fields(tmp_path):
    svc, fake = make(tmp_path)
    assert svc.add_game("", "fenris", "x.exe")
    assert svc.add_game("D4", " ", "x.exe")
    assert svc.add_game("D4", "fenris", "")
    assert len(svc.get_status()["games"]) == 1


def test_add_game_rejects_duplicate_code(tmp_path):
    svc, fake = make(tmp_path)
    assert svc.add_game("Other WoW", "wow", "x.exe")
    svc.add_game("D4", "fenris", "d.exe")
    assert svc.add_game("D4 again", "fenris", "d.exe")
    assert len(svc.get_status()["games"]) == 2


def test_remove_game(tmp_path):
    svc, fake = make(tmp_path)
    svc.add_game("D4", "fenris", "d.exe")
    svc.remove_game("fenris")
    assert [g["product_code"] for g in svc.get_status()["games"]] == ["wow"]


def test_set_launch_command_persists_and_shows_in_status(tmp_path):
    svc, fake = make(tmp_path, battlenet_launch_command="")
    assert svc.get_status()["launch_command"] == ""
    svc.set_launch_command("  /opt/new.sh --x  ")
    assert svc.get_status()["launch_command"] == "/opt/new.sh --x"
    fake.running.add("Battle.net.exe")
    assert svc.play("wow") is None


def test_save_sample_returns_message_from_collector(tmp_path):
    svc, fake = make(tmp_path)
    svc.deps.collect = lambda: {"ok": True, "path": "/home/deck/bnet-sample.zip",
                                "message": "Saved /home/deck/bnet-sample.zip"}
    assert svc.save_sample() == "Saved /home/deck/bnet-sample.zip"


def test_save_sample_never_raises(tmp_path):
    svc, fake = make(tmp_path)

    def boom():
        raise RuntimeError("disk full")

    svc.deps.collect = boom
    assert "disk full" in svc.save_sample()


WOWF = Game("World of Warcraft: Forever", "wowf", ["-uid wowf "])
D4 = Game("Diablo IV", "fenris", ["Diablo IV.exe"])


def test_detected_games_appear_in_status_instead_of_builtin_wow(tmp_path):
    svc, fake = make(tmp_path)
    fake.detected = [D4, WOWF]
    codes = [g["product_code"] for g in svc.get_status()["games"]]
    assert codes == ["fenris", "wowf"]


def test_play_detected_game_launches_its_uid(tmp_path):
    svc, fake = make(tmp_path)
    fake.detected = [WOWF]
    fake.running.add("Battle.net.exe")
    assert svc.play("wowf") is None
    assert fake.started == [["/opt/bnet.sh", "--exec=launch wowf"]]


def test_detected_game_running_is_seen_by_its_process_names(tmp_path):
    svc, fake = make(tmp_path)
    fake.detected = [WOWF]
    fake.running.add("-uid wowf ")
    assert svc.get_status()["games"][0]["running"] is True


def test_tick_closes_launcher_for_detected_game(tmp_path):
    svc, fake = make(tmp_path)
    fake.detected = [WOWF]
    fake.running.update({"Battle.net.exe", "-uid wowf "})
    svc.tick()
    assert len(fake.closed) == 1


def test_game_is_sent_with_the_setup_copied_from_the_running_battlenet(tmp_path):
    svc, fake = make(tmp_path, battlenet_launch_command="")
    fake.recipe = RECIPE
    fake.detected = [WOWF]
    fake.running.add("Battle.net.exe")
    assert svc.play("wowf") is None
    assert fake.started == [build_forward_command(RECIPE, "wowf")]
    st = svc.get_status()
    assert st["launch_command"] == ""


def test_typed_command_wins_over_the_copied_setup(tmp_path):
    svc, fake = make(tmp_path)
    fake.recipe = RECIPE
    fake.running.add("Battle.net.exe")
    svc.play("wow")
    assert fake.started[0][0] == "/opt/bnet.sh"


def test_no_running_battlenet_to_copy_gives_a_clear_error(tmp_path):
    svc, fake = make(tmp_path, battlenet_launch_command="")
    fake.detected = [WOWF]
    fake.running.add("Battle.net.exe")  # up, but Steam's launch command can't be found
    err = svc.play("wowf")
    assert "running Battle.net" in err
    assert fake.started == []


def test_status_names_the_shortcut_and_whether_it_starts_a_game(tmp_path):
    svc, fake = make(tmp_path, battlenet_launch_command="")
    assert svc.get_status()["shortcut"] is None
    fake.shortcut = dict(SHORTCUT, starts_a_game=True)
    assert svc.get_status()["shortcut"] == {"name": "Battle.net", "starts_a_game": True}


def test_check_update_uses_the_injected_download_and_hides_internals(tmp_path):
    svc, fake = make(tmp_path)
    svc.deps.http_get = lambda url: b'{"build": 5, "url": "x", "sha256": "y"}'
    r = svc.check_update()
    assert r["update_available"] is True and r["latest"] == 5
    assert "info" not in r


def test_check_update_and_install_update_never_raise(tmp_path):
    svc, fake = make(tmp_path)

    def boom(url):
        raise OSError("offline")

    svc.deps.http_get = boom
    assert svc.check_update()["ok"] is False
    assert svc.install_update()["ok"] is False


def test_status_includes_the_installed_build(tmp_path):
    svc, fake = make(tmp_path)
    (tmp_path / "plugin").mkdir()
    (tmp_path / "plugin" / "version.json").write_text('{"build": 42}')
    assert svc.get_status()["installed_build"] == 42


def test_close_launcher_returns_count(tmp_path):
    svc, fake = make(tmp_path)
    assert svc.close_launcher() == 1


def test_game_is_sent_using_its_launch_code(tmp_path):
    svc, fake = make(tmp_path, battlenet_launch_command="")
    fake.recipe = RECIPE
    fake.detected = [Game("World of Warcraft: Forever", "wowf", ["x"], exec_code="WoWF")]
    fake.running.add("Battle.net.exe")
    assert svc.play("wowf") is None
    assert fake.started == [build_forward_command(RECIPE, "WoWF")]


def test_status_and_update_check_use_the_saved_overlay_build(tmp_path):
    import json
    svc, fake = make(tmp_path)
    (tmp_path / "plugin").mkdir()
    (tmp_path / "plugin" / "version.json").write_text('{"build": 10}')
    overlay = tmp_path / "overlay"
    (overlay / "12").mkdir(parents=True)
    (overlay / "12" / ".ok").write_text("")
    (overlay / "current.json").write_text(json.dumps({"build": 12}))
    svc.overlay_dir = str(overlay)
    svc.deps.http_get = lambda url: b'{"build": 12, "url": "x", "sha256": "y"}'
    assert svc.get_status()["installed_build"] == 12
    assert svc.check_update()["update_available"] is False


def test_install_update_without_an_overlay_folder_returns_a_message_not_an_error(tmp_path):
    svc, fake = make(tmp_path)
    svc.overlay_dir = None
    svc.deps.http_get = lambda url: b'{"build": 99, "url": "https://raw.githubusercontent.com/thjelmar/battlenet-helper/main/x.zip", "sha256": "y"}'
    r = svc.install_update()
    assert r["ok"] is False and "by hand" in r["message"].lower()


def test_status_reports_the_running_build_separately_from_the_saved_one(tmp_path):
    import bnet_boot
    svc, fake = make(tmp_path)
    (tmp_path / "plugin").mkdir()
    (tmp_path / "plugin" / "version.json").write_text('{"build": 10}')
    bnet_boot._active_build = 0
    st = svc.get_status()
    assert st["running_build"] == 10 and st["installed_build"] == 10


def test_diagnostics_names_the_build_that_is_running(tmp_path):
    from bnet.service import diagnostics
    plugin = tmp_path / "plugin"
    plugin.mkdir()
    (plugin / "version.json").write_text('{"build": 7}')
    assert "running build (code in use now): 7" in diagnostics(str(plugin), str(tmp_path / "o"))


def test_only_games_added_by_hand_are_marked_custom(tmp_path):
    svc, fake = make(tmp_path)
    fake.detected = [WOWF]
    assert svc.add_game("My game", "mine", "mine.exe") is None
    games = {g["product_code"]: g for g in svc.get_status()["games"]}
    assert games["wowf"]["custom"] is False
    assert games["mine"]["custom"] is True


def test_play_waits_for_battlenet_to_be_ready_before_sending(tmp_path):
    svc, fake = make(tmp_path, battlenet_launch_command="")
    fake.shortcut, fake.recipe, fake.detected = SHORTCUT, RECIPE, [WOWF]
    polls = []
    sleeps = []

    def sleep(seconds):
        sleeps.append(seconds)
        if len(sleeps) == 2:
            fake.running.add("Battle.net.exe")  # the process appears, but is not ready yet

    svc.deps.sleep = sleep
    svc.deps.ready = lambda since: (polls.append(1), len(polls) >= 3)[1]
    assert svc.play("wowf") is None
    assert len(polls) == 3 and fake.started[-1] == build_forward_command(RECIPE, "wowf")


def test_play_sends_again_once_if_the_game_did_not_start(tmp_path):
    svc, fake = make(tmp_path, battlenet_launch_command="")
    fake.shortcut, fake.recipe, fake.detected = SHORTCUT, RECIPE, [WOWF]
    fake.running.add("Battle.net.exe")
    svc.deps.launched = lambda since: False
    assert "did not start" in svc.play("wowf")
    sends = [c for c in fake.started if c == build_forward_command(RECIPE, "wowf")]
    assert len(sends) == 2


def test_play_sends_once_if_the_game_started(tmp_path):
    svc, fake = make(tmp_path, battlenet_launch_command="")
    fake.shortcut, fake.recipe, fake.detected = SHORTCUT, RECIPE, [WOWF]
    fake.running.add("Battle.net.exe")
    svc.deps.launched = lambda since: True
    assert svc.play("wowf") is None
    assert len([c for c in fake.started if c == build_forward_command(RECIPE, "wowf")]) == 1


def test_play_tries_the_next_code_when_the_first_only_selects_the_game(tmp_path):
    svc, fake = make(tmp_path, battlenet_launch_command="")
    fake.shortcut, fake.recipe = SHORTCUT, RECIPE
    fake.detected = [Game("Classic", "classic_x", ["x.exe"], exec_code="WoWC", alt_codes=["alt_one", "alt_two"])]
    fake.running.add("Battle.net.exe")
    tried = []

    def launched(since):
        return len(fake.started) >= 4  # the third distinct code is the one that works

    svc.deps.launched = launched
    assert svc.play("classic_x") is None
    sent = [c[-1] for c in fake.started]
    assert any("WoWC" in c for c in sent) and any("alt_one" in c for c in sent) and any("alt_two" in c for c in sent)
    assert not any("alt_three" in c for c in sent)


def test_a_game_with_one_code_is_sent_twice_at_most(tmp_path):
    svc, fake = make(tmp_path, battlenet_launch_command="")
    fake.shortcut, fake.recipe, fake.detected = SHORTCUT, RECIPE, [WOWF]
    fake.running.add("Battle.net.exe")
    svc.deps.launched = lambda since: False
    assert "did not start" in svc.play("wowf")
    assert len(fake.started) == 2


def test_play_starts_battlenet_hidden_and_the_panel_button_starts_it_normally(tmp_path):
    svc, fake = make(tmp_path, battlenet_launch_command="")
    fake.shortcut, fake.recipe, fake.detected = SHORTCUT, RECIPE, [WOWF]
    fake.launched_after_start = True
    svc.deps.launched = lambda since: True

    def sleep(seconds):
        fake.running.add("Battle.net.exe")

    svc.deps.sleep = sleep
    assert svc.play("wowf") is None
    assert fake.started[0] == ["steam", "steam://rungameid/11033776712943927296//--autostarted/"]
    fake.running.discard("Battle.net.exe")
    fake.started.clear()
    assert svc.launch_battlenet() is None
    assert fake.started == [["steam", "steam://rungameid/11033776712943927296"]]


def test_play_starts_battlenet_normally_if_the_hidden_start_does_not_come_up(tmp_path):
    svc, fake = make(tmp_path, battlenet_launch_command="")
    fake.shortcut, fake.recipe, fake.detected = SHORTCUT, RECIPE, [WOWF]
    svc.deps.launched = lambda since: True

    def sleep(seconds):
        if len(fake.started) >= 2:  # only the plain start brings Battle.net up
            fake.running.add("Battle.net.exe")

    svc.deps.sleep = sleep
    assert svc.play("wowf") is None
    assert fake.started[0][1].endswith("//--autostarted/")
    assert fake.started[1] == ["steam", "steam://rungameid/11033776712943927296"]
