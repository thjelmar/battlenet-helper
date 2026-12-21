"""Patch status for Battle.net games.

Blizzard has no public API. Until a reliable signal is found in Battle.net's
local files (needs a sample from the owner's Deck), this returns "unknown"
and "not downloading". Nothing here raises.
"""
from .games import Game

UP_TO_DATE = "up_to_date"
UPDATE_NEEDED = "update_needed"
DOWNLOADING = "downloading"
UNKNOWN = "unknown"


def patch_state(game: Game, data_dir: str) -> str:
    return UNKNOWN


def is_downloading(data_dir: str) -> bool:
    return False
