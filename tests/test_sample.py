import zipfile

from bnet.sample import collect_sample, find_product_dbs


def make_prefix(root, name="123"):
    agent = root / name / "pfx" / "drive_c" / "ProgramData" / "Battle.net" / "Agent"
    agent.mkdir(parents=True)
    (agent / "product.db").write_bytes(b"DB")
    (agent / "Agent.9999").mkdir()
    (agent / "Agent.9999" / "x.log").write_text("hello")
    roaming = root / name / "pfx" / "drive_c" / "users" / "steamuser" / "AppData" / "Roaming" / "Battle.net"
    roaming.mkdir(parents=True)
    (roaming / "Battle.net.config").write_text("SavedAccountNames: me@example.com")
    return agent / "product.db"


def make_proc(root, pid, cmdline):
    d = root / str(pid)
    d.mkdir()
    (d / "cmdline").write_bytes(cmdline.replace(" ", "\0").encode() + b"\0")


def test_finds_product_db_in_compat_layout(tmp_path):
    db = make_prefix(tmp_path / "compatdata")
    assert find_product_dbs([str(tmp_path / "compatdata")]) == [str(db)]


def test_missing_root_is_ignored(tmp_path):
    assert find_product_dbs([str(tmp_path / "nope")]) == []


def test_zip_has_expected_files_and_no_config(tmp_path):
    make_prefix(tmp_path / "compatdata")
    proc = tmp_path / "proc"
    proc.mkdir()
    make_proc(proc, 5, "Z:\\x\\Wow.exe -foo")
    make_proc(proc, 6, "bash")
    out = tmp_path / "out.zip"
    result = collect_sample([str(tmp_path / "compatdata")], str(out), str(proc))
    assert result["ok"] is True
    with zipfile.ZipFile(out) as z:
        names = z.namelist()
        assert "bnet-sample/product.db" in names
        assert not any("config" in n.lower() for n in names)
        files = z.read("bnet-sample/agent-files.txt").decode()
        assert "Agent.9999/x.log" in files and "5" in files  # path and size
        procs_txt = z.read("bnet-sample/processes.txt").decode()
        assert "Wow.exe" in procs_txt and "bash" not in procs_txt


def test_extra_files_are_included_and_missing_ones_skipped(tmp_path):
    make_prefix(tmp_path / "compatdata")
    log = tmp_path / "launch.log"
    log.write_text("hello log")
    out = tmp_path / "o.zip"
    result = collect_sample([str(tmp_path / "compatdata")], str(out), str(tmp_path),
                            extra_files={"launch.log": str(log), "gone.log": str(tmp_path / "gone")})
    assert result["ok"]
    with zipfile.ZipFile(out) as z:
        assert z.read("bnet-sample/launch.log") == b"hello log"
        assert "bnet-sample/gone.log" not in z.namelist()


def test_extra_text_is_written_into_the_zip(tmp_path):
    make_prefix(tmp_path / "compatdata")
    out = tmp_path / "o.zip"
    collect_sample([str(tmp_path / "compatdata")], str(out), str(tmp_path),
                   extra_text={"shortcut.txt": "name=Battle.net"})
    with zipfile.ZipFile(out) as z:
        assert z.read("bnet-sample/shortcut.txt") == b"name=Battle.net"


def test_no_product_db_returns_clear_message(tmp_path):
    result = collect_sample([str(tmp_path)], str(tmp_path / "o.zip"), str(tmp_path))
    assert result["ok"] is False
    assert "product.db" in result["message"]
    assert not (tmp_path / "o.zip").exists()


def test_two_installs_go_in_separate_folders(tmp_path):
    make_prefix(tmp_path / "compatdata", "1")
    make_prefix(tmp_path / "compatdata", "2")
    out = tmp_path / "o.zip"
    assert collect_sample([str(tmp_path / "compatdata")], str(out), str(tmp_path))["ok"]
    with zipfile.ZipFile(out) as z:
        dbs = [n for n in z.namelist() if n.endswith("product.db")]
    assert len(dbs) == 2 and len(set(dbs)) == 2


def test_copy_to_sync_folder_copies_into_the_first_existing_folder(tmp_path):
    from bnet.sample import copy_to_sync_folder
    z = tmp_path / "bnet-sample.zip"
    z.write_bytes(b"zip")
    sync = tmp_path / "Sync"
    sync.mkdir()
    out = copy_to_sync_folder(str(z), [str(tmp_path / "nope"), str(sync)])
    assert out == str(sync / "bnet-sample.zip")
    assert (sync / "bnet-sample.zip").read_bytes() == b"zip"


def test_copy_to_sync_folder_returns_none_without_a_folder_or_on_error(tmp_path):
    from bnet.sample import copy_to_sync_folder
    z = tmp_path / "bnet-sample.zip"
    z.write_bytes(b"zip")
    assert copy_to_sync_folder(str(z), [str(tmp_path / "nope")]) is None
    assert copy_to_sync_folder(str(tmp_path / "missing.zip"), [str(tmp_path)]) is None


def _make_logs(tmp_path):
    prefix = tmp_path / "compatdata" / "NonSteamLaunchers" / "pfx" / "drive_c"
    logs = prefix / "users" / "steamuser" / "AppData" / "Local" / "Battle.net" / "Logs"
    logs.mkdir(parents=True)
    return tmp_path / "compatdata", logs


def test_filtered_client_log_keeps_only_launch_lines_and_drops_emails(tmp_path):
    from bnet.sample import client_log_text
    root, logs = _make_logs(tmp_path)
    (logs / "battle.net-1.log").write_text(
        "boring line\n"
        "Command line: --exec=launch wowf\n"
        "user someone@example.com started launch\n"
        "Launching product wowf now\n"
        "another boring line\n")
    text = client_log_text([str(root)])
    assert "--exec=launch wowf" in text and "Launching product wowf" in text
    assert "boring" not in text and "@" not in text


def test_filtered_client_log_says_so_when_there_are_no_logs(tmp_path):
    from bnet.sample import client_log_text
    assert "No Battle.net client logs" in client_log_text([str(tmp_path)])


def test_filtered_client_log_caps_the_size(tmp_path):
    from bnet.sample import client_log_text
    root, logs = _make_logs(tmp_path)
    (logs / "battle.net-1.log").write_text("launch line\n" * 5000)
    assert len(client_log_text([str(root)]).splitlines()) <= 410


def _make_agent(tmp_path):
    agent = tmp_path / "Agent"
    logs = agent / "Agent.9922" / "Logs"
    logs.mkdir(parents=True)
    return agent, logs


def test_agent_state_includes_patch_result_and_recent_operation_logs(tmp_path):
    from bnet.sample import agent_state_text
    agent, logs = _make_agent(tmp_path)
    (agent / ".patch.result").write_text("0")
    (logs / "Operations-1.log").write_text("op: update wowf progress 40%\nuser me@example.com did a thing\n")
    (logs / "Agent-1.log").write_text("not an operations log")
    text = agent_state_text(str(agent))
    assert ".patch.result" in text and "0" in text
    assert "update wowf progress" in text
    assert "@" not in text and "not an operations log" not in text


def test_agent_state_copes_with_missing_files(tmp_path):
    from bnet.sample import agent_state_text
    assert "no .patch.result" in agent_state_text(str(tmp_path)).lower()


def test_agent_state_limits_how_much_it_copies(tmp_path):
    from bnet.sample import agent_state_text
    agent, logs = _make_agent(tmp_path)
    for i in range(6):
        (logs / f"Operations-{i}.log").write_text(("x" * 50 + "\n") * 500)
    assert len(agent_state_text(str(agent))) < 30_000


def test_sample_zip_contains_agent_state(tmp_path):
    import zipfile
    from bnet.sample import collect_sample
    agent = tmp_path / "c" / "pfx" / "drive_c" / "ProgramData" / "Battle.net" / "Agent"
    agent.mkdir(parents=True)
    (agent / "product.db").write_bytes(b"x")
    (agent / ".patch.result").write_text("7")
    out = tmp_path / "s.zip"
    assert collect_sample([str(tmp_path / "c")], str(out), proc_root=str(tmp_path))["ok"]
    with zipfile.ZipFile(out) as z:
        assert "7" in z.read("bnet-sample/agent-state.txt").decode()


def test_product_lines_keep_one_copy_of_each_message_and_drop_emails(tmp_path):
    import zipfile
    from bnet.sample import client_log_text, PRODUCT_KEYWORDS
    root, logs = _make_logs(tmp_path)
    (logs / "battle.net-1.log").write_text(
        "D 2026-12-21 16:03:55.1 [GameProvider] {Main} Tried to insert an unbound entity with no uid. productCode=Fen_fenris\n"
        "D 2026-12-21 16:03:56.9 [GameProvider] {Main} Tried to insert an unbound entity with no uid. productCode=Fen_fenris\n"
        "D 2026-12-21 16:03:57.0 [ProductManager] {Main} Product modified: Fen ProductChangeFlags(type_name)\n"
        "I 2026-12-21 16:03:58.0 [Account] {Main} productCode=x for me@example.com\n"
        "I 2026-12-21 16:03:59.0 [Other] {Main} unrelated line\n")
    text = client_log_text([str(root)], PRODUCT_KEYWORDS, 250)
    assert text.count("productCode=Fen_fenris") == 1
    assert "Product modified: Fen" in text
    assert "@" not in text and "unrelated" not in text


def test_sample_zip_has_a_products_file(tmp_path):
    import zipfile
    from bnet.sample import collect_sample
    agent = tmp_path / "c" / "NS" / "pfx" / "drive_c" / "ProgramData" / "Battle.net" / "Agent"
    agent.mkdir(parents=True)
    (agent / "product.db").write_bytes(b"x")
    logs = tmp_path / "c" / "NS" / "pfx" / "drive_c" / "users" / "steamuser" / "AppData" / "Local" / "Battle.net" / "Logs"
    logs.mkdir(parents=True)
    (logs / "battle.net-1.log").write_text("D 2026-12-21 16:03:55.1 [GameProvider] {Main} productCode=Fen_fenris\n")
    out = tmp_path / "s.zip"
    assert collect_sample([str(tmp_path / "c")], str(out), proc_root=str(tmp_path))["ok"]
    with zipfile.ZipFile(out) as z:
        assert "Fen_fenris" in z.read("bnet-sample/client-log-products.txt").decode()


def test_exec_window_keeps_the_log_after_the_first_command_and_drops_emails(tmp_path):
    from bnet.sample import exec_window_text
    root, logs = _make_logs(tmp_path)
    lines = ["I 2026-12-21 19:02:00.0 [Main] {Main} before the command"]
    lines.append("I 2026-12-21 19:02:46.0 [Main] {Main} Command line arguments: {[0]=--exec=launch WoWC}")
    lines += [f"D 2026-12-21 19:02:47.{i} [X] {{Main}} after {i}" for i in range(5)]
    lines.append("I 2026-12-21 19:02:48.0 [Account] {Main} me@example.com")
    (logs / "battle.net-1.log").write_text("\n".join(lines) + "\n")
    text = exec_window_text([str(root)])
    assert "before the command" not in text and "after 4" in text and "--exec=launch WoWC" in text
    assert "@" not in text


def test_launch_lines_skip_the_flood_of_install_state_lines(tmp_path):
    from bnet.sample import client_log_text, LOG_KEYWORDS
    root, logs = _make_logs(tmp_path)
    (logs / "battle.net-1.log").write_text(
        "D 2026-12-21 19:02:19.9 [ProductState] {Main} InstallState (w3): currentOperation=Install currentOperationStatus=New\n"
        "D 2026-12-21 19:02:20.9 [ProductState] {Main} InstallState (wowf): currentOperation=UpToDate currentOperationStatus=Paused installed=1\n")
    text = client_log_text([str(root)], LOG_KEYWORDS, 400)
    assert "(w3)" not in text and "(wowf)" in text


def test_config_summary_keeps_simple_settings_and_drops_names_and_tokens(tmp_path):
    import json
    from bnet.sample import config_settings_text
    cfg = tmp_path / "NS" / "pfx" / "drive_c" / "users" / "steamuser" / "AppData" / "Roaming" / "Battle.net"
    cfg.mkdir(parents=True)
    (cfg / "Battle.net.config").write_text(json.dumps({
        "Client": {"GameLaunchWindowBehavior": "2", "AutoStart": "false", "StartMinimized": True,
                   "SavedAccountNames": "me@example.com", "AccessToken": "abc", "Name": "Teej",
                   "Nested": {"Deep": "1"}},
        "User": {"Client": {"PlayLaunchSound": "true"}}}))
    text = config_settings_text([str(tmp_path)])
    assert "GameLaunchWindowBehavior" in text and "StartMinimized" in text and "PlayLaunchSound" in text
    assert "me@example.com" not in text and "abc" not in text and "Teej" not in text and "Name" not in text


def test_config_summary_says_so_when_there_is_no_config(tmp_path):
    from bnet.sample import config_settings_text
    assert "No Battle.net.config" in config_settings_text([str(tmp_path)])
