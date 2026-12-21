import asyncio
import os

import decky  # provided by Decky Loader on the Deck

import bnet_boot

# Updates install into a folder this plugin can write to (Decky's own folder is root's).
# If a saved update is newer than the installed copy, run its Python code instead.
OVERLAY_DIR = os.path.join(decky.DECKY_PLUGIN_SETTINGS_DIR, "overlay")
bnet_boot.activate(OVERLAY_DIR, bnet_boot.read_build(decky.DECKY_PLUGIN_DIR))
try:
    from bnet.service import Service, make_deps
except Exception:  # a broken update: forget it for good and use the installed code
    bnet_boot.deactivate(OVERLAY_DIR)
    from bnet.service import Service, make_deps

WATCH_INTERVAL_SECONDS = 5


class Plugin:
    service: Service
    watcher: "asyncio.Task | None" = None

    async def _main(self):
        settings_path = os.path.join(decky.DECKY_PLUGIN_SETTINGS_DIR, "settings.json")
        data_dir = os.path.expanduser(
            "~/.local/share/Steam/steamapps/compatdata"
        )  # refined once patch status is built (Task 4 follow-up)
        log_path = os.path.join(decky.DECKY_PLUGIN_LOG_DIR, "launch.log")
        self.service = Service(settings_path, data_dir, make_deps(log_path, decky.DECKY_PLUGIN_DIR, OVERLAY_DIR),
                               log_path=log_path, plugin_dir=decky.DECKY_PLUGIN_DIR,
                               overlay_dir=OVERLAY_DIR)
        self.watcher = asyncio.create_task(self._watch())
        decky.logger.info("Battle.net Helper started")

    async def _watch(self):
        while True:
            self.service.tick()
            await asyncio.sleep(WATCH_INTERVAL_SECONDS)

    async def _unload(self):
        if self.watcher:
            self.watcher.cancel()
        decky.logger.info("Battle.net Helper stopped")

    async def get_status(self) -> dict:
        return self.service.get_status()

    async def launch_battlenet(self):
        return self.service.launch_battlenet()

    async def play(self, product_code: str):
        # play() waits for the launcher to start, so keep it off the event loop
        return await asyncio.to_thread(self.service.play, product_code)

    async def close_launcher(self) -> int:
        return self.service.close_launcher()

    async def set_auto_close(self, value: bool) -> None:
        self.service.set_auto_close(value)

    async def check_update(self) -> dict:
        return await asyncio.to_thread(self.service.check_update)

    async def install_update(self) -> dict:
        return await asyncio.to_thread(self.service.install_update)

    async def save_sample(self) -> str:
        return await asyncio.to_thread(self.service.save_sample)

    async def set_launch_command(self, command: str) -> None:
        self.service.set_launch_command(command)

    async def add_game(self, name: str, product_code: str, process_name: str):
        return self.service.add_game(name, product_code, process_name)

    async def remove_game(self, product_code: str) -> None:
        self.service.remove_game(product_code)
