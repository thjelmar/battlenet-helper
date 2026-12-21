import os
import time

from bnet import patch
from bnet.games import Game, WOW
from bnet.patch import is_downloading, patch_state

WOWF = Game("World of Warcraft: Forever", "wowf", ["-uid wowf "])
NOW = 2_000_000_000


def make_data(tmp_path, ops_lines=None, client_lines=None, age=10):
    """A Proton prefix with an Agent folder and a Battle.net client log."""
    drive_c = tmp_path / "compat" / "NonSteamLaunchers" / "pfx" / "drive_c"
    agent = drive_c / "ProgramData" / "Battle.net" / "Agent"
    (agent / "Agent.9922" / "Logs").mkdir(parents=True)
    (agent / "product.db").write_bytes(b"x")
    if ops_lines is not None:
        p = agent / "Agent.9922" / "Logs" / "Operations-20261221T164133.log"
        p.write_text("\n".join(ops_lines) + "\n")
        os.utime(p, (NOW - age, NOW - age))
    if client_lines is not None:
        logs = drive_c / "users" / "steamuser" / "AppData" / "Local" / "Battle.net" / "Logs"
        logs.mkdir(parents=True)
        p = logs / "battle.net-20261221T164131.130908.log"
        p.write_text("\n".join(client_lines) + "\n")
        os.utime(p, (NOW - age, NOW - age))
    return str(tmp_path / "compat")


UPTODATE = ("D 2026-12-21 16:41:37.231664 [ProductState] {Main} InstallState (wowf): "
            "currentOperation=UpToDate currentOperationStatus=Paused installed=1 playable=1")
VERSION_ONLY = [
    "[I 2026-12-21 16:41:37.0485] Reservation Canceled for wowf:OP_VERSION",
    "[I 2026-12-21 16:41:40.0505] Concurrent operation OP_VERSION for 'wowf' completed",
]


def test_unknown_when_there_is_no_data(tmp_path):
    assert patch_state(WOW, str(tmp_path), True, now=NOW) == "unknown"
    assert patch_state(WOW, "/does/not/exist", True, now=NOW) == "unknown"
    assert is_downloading("/does/not/exist", now=NOW) is False


def test_up_to_date_when_battlenet_runs_and_the_client_says_so(tmp_path):
    data = make_data(tmp_path, VERSION_ONLY, [UPTODATE])
    assert patch_state(WOWF, data, True, now=NOW) == "up_to_date"


def test_unknown_when_battlenet_is_closed_because_the_log_may_be_old(tmp_path):
    data = make_data(tmp_path, VERSION_ONLY, [UPTODATE])
    assert patch_state(WOWF, data, False, now=NOW) == "unknown"


def test_unknown_when_the_client_reports_something_we_have_not_seen(tmp_path):
    data = make_data(tmp_path, VERSION_ONLY, [UPTODATE.replace("UpToDate", "Mystery")])
    assert patch_state(WOWF, data, True, now=NOW) == "unknown"


def test_the_last_state_in_the_log_wins(tmp_path):
    data = make_data(tmp_path, VERSION_ONLY, [UPTODATE.replace("UpToDate", "Mystery"), UPTODATE])
    assert patch_state(WOWF, data, True, now=NOW) == "up_to_date"


def test_downloading_while_the_agent_has_an_unfinished_update_for_the_game(tmp_path):
    ops = ["[I 2026-12-21 16:30:00.0000] Queue operation - OP_UPDATE for 'wowf'",
           "[I 2026-12-21 16:30:00.0001] Active operation nullptr replaced by OP_UPDATE for 'wowf'"]
    data = make_data(tmp_path, ops, [UPTODATE])
    assert patch_state(WOWF, data, False, now=NOW) == "downloading"
    assert is_downloading(data, now=NOW) is True


def test_not_downloading_once_the_update_completes(tmp_path):
    ops = ["[I x] Queue operation - OP_UPDATE for 'wowf'",
           "[I x] OP_UPDATE for 'wowf' completed"]
    data = make_data(tmp_path, ops, [UPTODATE])
    assert is_downloading(data, now=NOW) is False


def test_version_checks_and_the_agents_own_update_do_not_count_as_downloading(tmp_path):
    ops = ["[I x] Queue operation - OP_VERSION for 'wowf'",
           "[I x] Queue operation - OP_UPDATE for 'agent'",
           "[I x] Queue operation - OP_UPDATE for 'battle.net'"]
    data = make_data(tmp_path, ops, [UPTODATE])
    assert is_downloading(data, now=NOW) is False


def test_an_old_unfinished_update_is_ignored(tmp_path):
    data = make_data(tmp_path, ["[I x] Queue operation - OP_UPDATE for 'wowf'"], [UPTODATE],
                     age=patch.STALE_SECONDS + 60)
    assert is_downloading(data, now=NOW) is False


def test_another_game_downloading_does_not_change_this_games_state(tmp_path):
    data = make_data(tmp_path, ["[I x] Queue operation - OP_UPDATE for 'fenris'"], [UPTODATE])
    assert patch_state(WOWF, data, True, now=NOW) == "up_to_date"
    assert is_downloading(data, now=NOW) is True


def test_a_running_game_counts_as_up_to_date_even_after_battlenet_closed(tmp_path):
    data = make_data(tmp_path, VERSION_ONLY, [UPTODATE])
    assert patch_state(WOWF, data, False, game_running=True, now=NOW) == "up_to_date"


def test_a_running_game_with_an_unfinished_update_is_still_downloading(tmp_path):
    data = make_data(tmp_path, ["[I x] Queue operation - OP_UPDATE for 'wowf'"], [UPTODATE])
    assert patch_state(WOWF, data, False, game_running=True, now=NOW) == "downloading"


def test_a_running_game_is_up_to_date_even_with_no_logs_at_all(tmp_path):
    assert patch_state(WOWF, str(tmp_path), False, game_running=True, now=NOW) == "up_to_date"


def test_update_needed_when_the_client_says_an_update_is_waiting(tmp_path):
    waiting = UPTODATE.replace("UpToDate", "Update").replace("Paused", "New")
    data = make_data(tmp_path, VERSION_ONLY, [waiting])
    assert patch_state(WOWF, data, True, now=NOW) == "update_needed"
    assert patch_state(WOWF, data, False, now=NOW) == "unknown"  # the log may be old


def test_a_running_game_is_up_to_date_even_if_the_log_says_update(tmp_path):
    waiting = UPTODATE.replace("UpToDate", "Update")
    data = make_data(tmp_path, VERSION_ONLY, [waiting])
    assert patch_state(WOWF, data, True, now=NOW, game_running=True) == "up_to_date"


UNFINISHED = ["[I 2026-12-21 16:26:49.0579] Reservation Created for wowf:OP_UPDATE",
              "[I 2026-12-21 16:26:49.0999] Queue operation - OP_UPDATE for 'wowf'",
              "[I 2026-12-21 16:26:49.0000] Active operation nullptr replaced by OP_UPDATE for 'wowf'"]
RUNNING = ("D 2026-12-21 16:34:30.788523 [ProductState] {Main} InstallState (wowf): "
           "bytesToDownload=17622355737 updatesToApplySize=1 downloadRate=5 downloadRemaining=1 progress=0.626")
FINISHED = ("D 2026-12-21 16:38:41.014699 [ProductState] {Main} InstallState (wowf): "
            "currentOperationStatus=Finalizing bytesToDownload=0 updatesToApplySize=0 downloadRate=0 progress=1 playable=1")


def test_downloading_while_the_client_shows_progress_below_one(tmp_path):
    data = make_data(tmp_path, UNFINISHED, [RUNNING])
    assert patch_state(WOWF, data, True, now=NOW) == "downloading"


def test_up_to_date_when_the_client_says_the_download_finished_even_if_the_agent_never_does(tmp_path):
    data = make_data(tmp_path, UNFINISHED, [RUNNING, FINISHED])
    assert patch_state(WOWF, data, True, now=NOW) == "up_to_date"


def test_a_newer_download_after_a_finished_one_counts_as_downloading(tmp_path):
    again = RUNNING.replace("2026-12-21 16:34:30", "2026-12-21 16:50:00")
    data = make_data(tmp_path, UNFINISHED, [FINISHED, again])
    assert patch_state(WOWF, data, True, now=NOW) == "downloading"


def test_finished_download_counts_even_after_battlenet_is_closed(tmp_path):
    data = make_data(tmp_path, UNFINISHED, [RUNNING, FINISHED])
    assert patch_state(WOWF, data, False, now=NOW) == "up_to_date"
    assert is_downloading(data, now=NOW) is False


def test_a_finished_line_from_before_the_download_started_does_not_count(tmp_path):
    older = FINISHED.replace("2026-12-21 16:38:41", "2026-12-21 15:00:00")
    data = make_data(tmp_path, UNFINISHED, [older])
    assert patch_state(WOWF, data, False, now=NOW) == "downloading"
    assert is_downloading(data, now=NOW) is True
