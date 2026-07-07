from dataclasses import dataclass
from pathlib import Path

import yaml

from app.config import get_settings


@dataclass(frozen=True)
class WatchlistItem:
    symbol: str
    name: str
    sector: str
    region: str
    currency: str


def load_watchlist() -> list[WatchlistItem]:
    path = Path(get_settings().watchlist_path)
    if not path.is_absolute():
        path = Path(__file__).resolve().parent.parent / path
    data = yaml.safe_load(path.read_text())
    return [WatchlistItem(**item) for item in data["instruments"]]


def watchlist_symbols() -> set[str]:
    return {i.symbol for i in load_watchlist()}


def sector_of(symbol: str) -> str | None:
    for item in load_watchlist():
        if item.symbol == symbol:
            return item.sector
    return None
