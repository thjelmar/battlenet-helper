import shlex
import subprocess

from .games import Game
from .settings import Settings


class LaunchError(Exception):
    pass


def battlenet_command(s: Settings) -> list:
    cmd = shlex.split(s.battlenet_launch_command or "")
    if not cmd:
        raise LaunchError("Battle.net launch command is not set")
    return cmd


def game_command(game: Game, s: Settings) -> list:
    return battlenet_command(s) + [f"--exec=launch {game.product_code}"]


def start(cmd: list, popen=subprocess.Popen) -> None:
    popen(cmd, start_new_session=True, stdin=subprocess.DEVNULL,
          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
