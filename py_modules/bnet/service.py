import time
from dataclasses import dataclass, field
from typing import Callable

import os

import bnet_boot

from . import detect, launcher, procs, sample, shortcuts, updater
from . import patch as patch_mod
from . import ready as ready_mod
from . import recipe as recipe_mod
from .games import Game, all_games
from .settings import load_settings, save_settings

LAUNCHER_START_WAIT_SECONDS = 5
EARLY_EXIT_WAIT_SECONDS = 3
LAUNCHER_START_TIMEOUT_SECONDS = 60
HIDDEN_START_FLAG = "--autostarted"  # with Battle.net's own "launch minimized to the system tray" setting
HIDDEN_START_TIMEOUT_SECONDS = 30
LAUNCHER_READY_TIMEOUT_SECONDS = 60
GAME_START_CHECK_SECONDS = 20
NO_SHORTCUT = "No Battle.net shortcut found in Steam. Add one, or enter a launch command in Settings."


def diagnostics(plugin_dir: str, overlay_dir: str = "") -> str:
    """Facts that decide whether the plugin can update itself."""
    lines = [f"plugin_dir: {plugin_dir}", f"installed_build: {updater.installed_build(plugin_dir)}",
             f"overlay_dir: {overlay_dir}",
             f"build in use (installed or saved update): {updater.effective_build(plugin_dir, overlay_dir)}",
             f"running build (code in use now): {bnet_boot.running_build(plugin_dir)}"]
    try:
        lines.append(f"running as uid: {os.getuid()}")
        lines.append(f"plugin folder owner uid: {os.stat(plugin_dir).st_uid}")
    except (AttributeError, OSError) as e:
        lines.append(f"owner check failed: {e}")
    lines.append(f"plugin folder writable: {os.access(plugin_dir, os.W_OK)}")
    lines.append(f"overlay folder writable: {updater._can_write(overlay_dir)}")
    return "\n".join(lines) + "\n"


def make_deps(log_path: str, plugin_dir: str = "", overlay_dir: str = "") -> "Deps":
    """The real dependencies, with program output and the sample both using log_path."""
    home = os.path.expanduser("~")

    def collect():
        result = sample.collect_sample(
            sample.default_roots(home), os.path.join(home, "bnet-sample.zip"),
            extra_files={"launch.log": log_path},
            extra_text={
                "shortcuts.txt": "\n".join(repr(s) for s in shortcuts.find_battlenet_shortcuts()) + "\n",
                "diagnostics.txt": diagnostics(plugin_dir, overlay_dir),
            })
        if result.get("ok"):
            synced = sample.copy_to_sync_folder(result["path"], [os.path.join(home, "Sync")])
            if synced:
                result["message"] += f" and copied it to {synced}"
        return result

    roots = sample.default_roots(home)
    return Deps(start=lambda cmd: launcher.start(cmd, log_path=log_path), collect=collect,
                ready=lambda since: ready_mod.launcher_ready(roots, since),
                launched=lambda since: ready_mod.game_launched(roots, since))


def _default_pids(names):
    return procs.find_pids(names)


def _default_close(game_names):
    return procs.close_launcher(game_process_names=game_names)


def _default_collect():
    home = os.path.expanduser("~")
    return sample.collect_sample(sample.default_roots(home), os.path.join(home, "bnet-sample.zip"))


_detector = None


def _get_detector() -> detect.Detector:
    global _detector
    if _detector is None:
        _detector = detect.Detector()
    return _detector


def _default_detect():
    return _get_detector().games()


@dataclass
class Deps:
    pids: Callable = _default_pids
    start: Callable = launcher.start
    close: Callable = _default_close
    patch: Callable = patch_mod.patch_state
    downloading: Callable = patch_mod.is_downloading
    sleep: Callable = time.sleep
    ready: Callable = lambda since: True      # Battle.net's main window is up
    launched: Callable = lambda since: True   # Battle.net started a game
    collect: Callable = _default_collect
    detect: Callable = _default_detect
    http_get: Callable = updater._http_get
    recipe: Callable = recipe_mod.find_recipe
    shortcut: Callable = shortcuts.find_battlenet_shortcut


class Service:
    """Back end logic. Every public method returns plain data and never raises."""

    def __init__(self, settings_path: str, data_dir: str, deps: Deps = None, log_path: str = None,
                 plugin_dir: str = None, overlay_dir: str = None):
        self.settings_path = settings_path
        self.data_dir = data_dir
        self.deps = deps or Deps()
        self.log_path = log_path
        self.plugin_dir = plugin_dir or ""
        self.overlay_dir = overlay_dir
        self._handled: set = set()  # games whose launcher close was already dealt with

    def _settings(self):
        return load_settings(self.settings_path)

    def _games(self, s) -> list:
        try:
            detected = self.deps.detect()
        except Exception:
            detected = []
        return all_games(s, detected)

    def _shortcut(self):
        try:
            return self.deps.shortcut()
        except Exception:
            return None

    def _launcher_running(self) -> bool:
        return bool(self.deps.pids(procs.LAUNCHER_NAMES))

    def _game_running(self, game: Game) -> bool:
        return bool(self.deps.pids(game.process_names))

    def get_status(self) -> dict:
        try:
            s = self._settings()
            shortcut = self._shortcut()
            launcher_running = self._launcher_running()
            custom_codes = {e.get("product_code") for e in s.custom_games if isinstance(e, dict)}
            return {
                "launcher_running": launcher_running,
                "auto_close": s.auto_close_launcher,
                "launch_command": s.battlenet_launch_command,
                "installed_build": updater.effective_build(self.plugin_dir, self.overlay_dir),
                "running_build": bnet_boot.running_build(self.plugin_dir),
                "shortcut": ({"name": shortcut["name"], "starts_a_game": shortcut["starts_a_game"]}
                             if shortcut else None),
                "games": [
                    {
                        "name": g.name,
                        "product_code": g.product_code,
                        "running": self._game_running(g),
                        "patch": self.deps.patch(g, self.data_dir, launcher_running, game_running=self._game_running(g)),
                        "custom": g.product_code in custom_codes,
                    }
                    for g in self._games(s)
                ],
                "error": None,
            }
        except Exception as e:  # status must never crash the panel
            return {"launcher_running": False, "auto_close": True, "launch_command": "",
                    "installed_build": 0, "running_build": 0, "shortcut": None, "games": [], "error": str(e)}

    def _start(self, cmd) -> "str | None":
        try:
            handle = self.deps.start(cmd)
        except OSError as e:
            return f"Could not start {cmd[0]}: {e}"
        self.deps.sleep(EARLY_EXIT_WAIT_SECONDS)
        code = handle.poll() if hasattr(handle, "poll") else None
        if code is not None and code != 0:
            return f"{os.path.basename(cmd[0])} exited right away (code {code}).{self._log_tail()}"
        return None

    def _log_tail(self, lines: int = 4) -> str:
        if not self.log_path:
            return ""
        try:
            with open(self.log_path, encoding="utf-8", errors="replace") as f:
                last = [ln.strip() for ln in f.read().splitlines() if ln.strip()][-lines:]
        except OSError:
            return ""
        return (" Last output: " + " | ".join(last)) if last else ""

    def _launcher_command(self, s, hidden: bool = False) -> list:
        """What starts Battle.net: the typed command, else the Steam shortcut. `hidden` adds the flag
        that makes Battle.net start in the tray when its own minimized-start setting is on."""
        if s.battlenet_launch_command:
            return launcher.battlenet_command(s)
        shortcut = self._shortcut()
        if shortcut:
            url = f"steam://rungameid/{shortcut['gameid']}"
            return ["steam", url + (f"//{HIDDEN_START_FLAG}/" if hidden else "")]
        raise launcher.LaunchError(NO_SHORTCUT)

    def _game_command(self, game: Game, s, code: str = None) -> list:
        """What sends a game to Battle.net: the typed command, else the setup of the running copy."""
        if s.battlenet_launch_command:
            return launcher.game_command(game, s)
        try:
            found = self.deps.recipe()
        except Exception:
            found = None
        if not found:
            raise launcher.LaunchError(
                "Could not find the running Battle.net to send the game to. "
                "Start Battle.net from Steam first, or enter a launch command in Settings.")
        return recipe_mod.build_forward_command(found, code or game.launch_code)

    def launch_battlenet(self, hidden: bool = False) -> "str | None":
        try:
            cmd = self._launcher_command(self._settings(), hidden)
        except launcher.LaunchError as e:
            return str(e)
        if self._launcher_running():
            return None
        return self._start(cmd)

    def _wait_for_launcher(self, timeout: int = LAUNCHER_START_TIMEOUT_SECONDS) -> bool:
        for _ in range(timeout):
            if self._launcher_running():
                self.deps.sleep(LAUNCHER_START_WAIT_SECONDS)  # let it finish starting up
                return True
            self.deps.sleep(1)
        return False

    def play(self, product_code: str) -> "str | None":
        s = self._settings()
        game = next((g for g in self._games(s) if g.product_code == product_code), None)
        if game is None:
            return f"Unknown game: {product_code}"
        if self._game_running(game):
            return None
        if not self._launcher_running():
            since = time.time()
            err = self.launch_battlenet(hidden=True)
            if err:
                return err
            if not self._wait_for_launcher(HIDDEN_START_TIMEOUT_SECONDS):
                # The hidden start may not be understood: start it the normal way instead.
                self._note("Battle.net did not come up with the hidden start; starting it normally.")
                err = self.launch_battlenet()
                if err:
                    return err
                since = time.time()
                if not self._wait_for_launcher():
                    return (f"Battle.net did not start within {LAUNCHER_START_TIMEOUT_SECONDS} seconds."
                            f"{self._log_tail()}")
            self._wait_until_ready(since)
        # The first code is sent twice (a command that arrives too early only selects the game),
        # then each other code the game has. Stop as soon as Battle.net starts the game.
        codes = game.launch_codes
        for code in [codes[0]] + codes:
            try:
                cmd = self._game_command(game, s, code)  # after the launch: it copies the running Battle.net
            except launcher.LaunchError as e:
                return str(e)
            sent_at = time.time()
            err = self._start(cmd)
            if err:
                return err
            for _ in range(GAME_START_CHECK_SECONDS):
                if self.deps.launched(sent_at) or self._game_running(game):
                    self._note(f"Battle.net started {game.name} with code '{code}'.")
                    return None
                self.deps.sleep(1)
            self._note(f"Battle.net did not start {game.name} with code '{code}'.")
        return (f"Battle.net did not start {game.name}. It may need an update, "
                "or you may have to press Play in Battle.net.")

    def _note(self, text: str) -> None:
        if not self.log_path:
            return
        try:
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(f"=== {time.strftime('%Y-%m-%d %H:%M:%S')} plugin: {text}\n")
        except OSError:
            pass

    def _wait_until_ready(self, since: float) -> None:
        for _ in range(LAUNCHER_READY_TIMEOUT_SECONDS):
            if self.deps.ready(since):
                self.deps.sleep(1)
                return
            self.deps.sleep(1)

    def close_launcher(self) -> int:
        names = [n for g in self._games(self._settings()) for n in g.process_names]
        return self.deps.close(names)

    def set_auto_close(self, value: bool) -> None:
        s = self._settings()
        s.auto_close_launcher = bool(value)
        save_settings(self.settings_path, s)

    def check_update(self) -> dict:
        r = updater.check(self.plugin_dir, self.overlay_dir, get=self.deps.http_get)
        r.pop("info", None)
        return r

    def install_update(self) -> dict:
        return updater.install(self.plugin_dir, self.overlay_dir, get=self.deps.http_get)

    def save_sample(self) -> str:
        """Save a sample of Battle.net's data to ~/bnet-sample.zip. Returns a message."""
        try:
            return self.deps.collect()["message"]
        except Exception as e:
            return f"Could not save the sample: {e}"

    def set_launch_command(self, command: str) -> None:
        s = self._settings()
        s.battlenet_launch_command = command.strip()
        save_settings(self.settings_path, s)

    def add_game(self, name: str, product_code: str, process_name: str) -> "str | None":
        name, code, proc = name.strip(), product_code.strip(), process_name.strip()
        if not (name and code and proc):
            return "Name, product code and program name are all required"
        s = self._settings()
        if any(g.product_code == code for g in self._games(s)):
            return f"A game with product code '{code}' already exists"
        s.custom_games.append({"name": name, "product_code": code, "process_name": proc})
        save_settings(self.settings_path, s)
        return None

    def remove_game(self, product_code: str) -> None:
        s = self._settings()
        s.custom_games = [e for e in s.custom_games
                          if not (isinstance(e, dict) and e.get("product_code") == product_code)]
        save_settings(self.settings_path, s)

    def tick(self) -> None:
        """One watcher step. Closes the launcher once per game session."""
        try:
            s = self._settings()
            games = self._games(s)
            launcher_up = self._launcher_running()
            all_names = [n for g in games for n in g.process_names]
            for g in games:
                code = g.product_code
                if not self._game_running(g):
                    self._handled.discard(code)
                elif code in self._handled:
                    continue
                elif not launcher_up:
                    self._handled.add(code)  # launcher already gone: leave it alone
                elif s.auto_close_launcher and not self.deps.downloading(self.data_dir):
                    self.deps.close(all_names)
                    self._handled.add(code)
                    launcher_up = False
        except Exception:
            pass  # the watcher must never crash the plugin
