from dataclasses import dataclass

from .settings import Settings


@dataclass
class Game:
    name: str
    product_code: str
    process_names: list
    exec_code: str = ""  # what Battle.net calls the game in "--exec=launch <code>", if different

    @property
    def launch_code(self) -> str:
        return self.exec_code or self.product_code


WOW = Game("World of Warcraft", "wow", ["Wow.exe"])


def _custom_game(entry) -> "Game | None":
    if not isinstance(entry, dict):
        return None
    name = str(entry.get("name", "")).strip()
    code = str(entry.get("product_code", "")).strip()
    proc = str(entry.get("process_name", "")).strip()
    if not (name and code and proc):
        return None
    return Game(name, code, [proc])


def all_games(s: Settings, detected=None) -> list:
    """Detected games, or the built-in WoW entry when detection found nothing."""
    games = list(detected) if detected else [WOW]
    for entry in s.custom_games:
        g = _custom_game(entry)
        if g and all(g.product_code != x.product_code for x in games):
            games.append(g)
    return games
