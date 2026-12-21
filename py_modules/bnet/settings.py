import json
import os
from dataclasses import asdict, dataclass, field, fields


@dataclass
class Settings:
    auto_close_launcher: bool = True
    battlenet_launch_command: str = ""
    custom_games: list = field(default_factory=list)


def save_settings(path: str, s: Settings) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(asdict(s), f, indent=2)


def load_settings(path: str) -> Settings:
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("settings must be an object")
        known = {f.name for f in fields(Settings)}
        return Settings(**{k: v for k, v in data.items() if k in known})
    except FileNotFoundError:
        return Settings()
    except (OSError, ValueError, TypeError):
        s = Settings()
        try:
            save_settings(path, s)
        except OSError:
            pass
        return s
