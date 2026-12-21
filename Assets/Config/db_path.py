from __future__ import annotations

import os
import shutil
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

_db_root_value = os.getenv("DB_ROOT", "Assets/Data/DataBase").strip()
if not _db_root_value:
    raise ValueError("DB_ROOT is not configured.")

DB_ROOT = Path(_db_root_value).expanduser()
if not DB_ROOT.is_absolute():
    DB_ROOT = PROJECT_ROOT / DB_ROOT

DB_ROOT = DB_ROOT.resolve()
DB_ROOT.mkdir(parents=True, exist_ok=True)


def get_path(name: str, *, is_directory: bool = False) -> Path:
    """Resolve a required path relative to DB_ROOT and create its directory."""
    if not isinstance(name, str) or not name.strip():
        raise TypeError("name must be a non-empty string.")

    if not isinstance(is_directory, bool):
        raise TypeError("is_directory must be a bool.")

    value = os.getenv(name)
    if value is None or not value.strip():
        raise ValueError(f"{name} is not configured.")

    path = Path(value.strip()).expanduser()
    if not path.is_absolute():
        path = DB_ROOT / path

    path = path.resolve()
    directory = path if is_directory else path.parent
    directory.mkdir(parents=True, exist_ok=True)

    return path


CANDLE_SHAPE_DB_PATH = get_path("CANDLE_SHAPE_DB_PATH")
CANDLE_SHAPE_MODEL_DIR = get_path(
    "CANDLE_SHAPE_MODEL_DIR",
    is_directory=True,
)

POI_DB_PATH = get_path("POI_DB_PATH")
CANDLE_CLOSURE_DB_PATH = get_path("CANDLE_CLOSURE_DB_PATH")
CANDLE_CACHE_DB_PATH = get_path("CANDLE_CACHE_DB_PATH")
ENTRY_TRADES_DB_PATH = get_path("ENTRY_TRADES_DB_PATH")
CISD_PATH = get_path("CISD_PATH")
CANDLE_RELATIONSHIP_DB_PATH = get_path("CANDLE_RELATIONSHIP_DB_PATH")
POI_MITIGATION_DB_PATH = get_path("POI_MITIGATION_DB_PATH")
PREV_CANDLE_EV_DB_PATH = get_path("PREV_CANDLE_EV_DB_PATH")
CANDLE_TRADES_DB_PATH = get_path("CANDLE_TRADES_DB_PATH")
CALENDAR_DB_PATH = get_path("CALENDAR_DB_PATH")



def clear_db_root() -> None:
    """Confirm, delete DB_ROOT, then exit the process."""
    target = DB_ROOT.resolve()
    project_root = PROJECT_ROOT.resolve()

    if (
        target == Path(target.anchor)
        or target == project_root
        or project_root.is_relative_to(target)
    ):
        raise ValueError(f"Refusing to delete unsafe path: {target}")

    confirmation = input(
        f"Delete everything inside this directory?\n{target}\n[y/N]: "
    ).strip().casefold()

    if confirmation != "y":
        print("Deletion cancelled.")
        return

    if not target.exists():
        print(f"Nothing to delete; {target} does not exist.")
        return

    shutil.rmtree(target)
    print(f"Deleted {target}. Exiting.")
    raise SystemExit(0)
