"""Data-ingestie voor de watchlist via yfinance: koersen, fundamentals, nieuws.

Idempotent: bestaande koersdagen en nieuws-URL's worden overgeslagen, zodat de
pipeline veilig herhaald kan draaien (handmatig of via een scheduler).
"""
import logging
from datetime import datetime, timezone

import yfinance as yf
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.log import record
from app.models import Fundamental, FxRate, NewsItem, PriceBar
from app.watchlist import WatchlistItem, load_watchlist

logger = logging.getLogger(__name__)

PRICE_HISTORY_PERIOD = "1y"
MAX_NEWS_PER_SYMBOL = 10
FX_PAIRS = {"EURUSD": "EURUSD=X"}  # nodig om USD-posities in EUR te waarderen


def ingest_fx(db: Session) -> int:
    added = 0
    for pair, ticker in FX_PAIRS.items():
        existing = set(db.execute(select(FxRate.rate_date).where(FxRate.pair == pair)).scalars())
        history = yf.Ticker(ticker).history(period=PRICE_HISTORY_PERIOD)
        for ts, row in history.iterrows():
            rate_date = ts.date()
            if rate_date in existing or row.isna().any():
                continue
            db.add(FxRate(pair=pair, rate_date=rate_date, rate=float(row["Close"])))
            added += 1
    db.flush()
    return added


def ingest_prices(db: Session, item: WatchlistItem) -> int:
    existing = set(
        db.execute(select(PriceBar.bar_date).where(PriceBar.symbol == item.symbol)).scalars()
    )
    history = yf.Ticker(item.symbol).history(period=PRICE_HISTORY_PERIOD, auto_adjust=True)
    added = 0
    for ts, row in history.iterrows():
        bar_date = ts.date()
        if bar_date in existing or row.isna().any():
            continue
        db.add(
            PriceBar(
                symbol=item.symbol,
                bar_date=bar_date,
                open=float(row["Open"]),
                high=float(row["High"]),
                low=float(row["Low"]),
                close=float(row["Close"]),
                volume=float(row["Volume"]),
            )
        )
        added += 1
    db.flush()
    return added


_FUNDAMENTAL_FIELDS = {
    "market_cap": "marketCap",
    "trailing_pe": "trailingPE",
    "forward_pe": "forwardPE",
    "dividend_yield": "dividendYield",
    "revenue_growth": "revenueGrowth",
    "profit_margin": "profitMargins",
    "analyst_target_price": "targetMeanPrice",
}


def ingest_fundamentals(db: Session, item: WatchlistItem) -> bool:
    info = yf.Ticker(item.symbol).info or {}
    if not info.get("marketCap") and not info.get("trailingPE"):
        return False
    values = {col: info.get(key) for col, key in _FUNDAMENTAL_FIELDS.items()}
    raw = {k: v for k, v in info.items() if isinstance(v, (int, float, str, bool)) or v is None}
    db.add(Fundamental(symbol=item.symbol, raw=raw, **values))
    db.flush()
    return True


def ingest_news(db: Session, item: WatchlistItem) -> int:
    existing_urls = set(
        db.execute(select(NewsItem.url).where(NewsItem.symbol == item.symbol)).scalars()
    )
    added = 0
    for entry in (yf.Ticker(item.symbol).news or [])[:MAX_NEWS_PER_SYMBOL]:
        content = entry.get("content", entry)  # yfinance >= 0.2.50 nest onder "content"
        url = (content.get("canonicalUrl") or {}).get("url") or content.get("link") or ""
        title = content.get("title") or ""
        if not url or not title or url in existing_urls:
            continue
        pub_date = content.get("pubDate") or content.get("displayTime")
        published_at = None
        if isinstance(pub_date, str):
            try:
                published_at = datetime.fromisoformat(pub_date.replace("Z", "+00:00"))
            except ValueError:
                pass
        elif isinstance(entry.get("providerPublishTime"), (int, float)):
            published_at = datetime.fromtimestamp(entry["providerPublishTime"], tz=timezone.utc)
        db.add(
            NewsItem(
                symbol=item.symbol,
                url=url,
                title=title,
                publisher=(content.get("provider") or {}).get("displayName", "") if isinstance(content.get("provider"), dict) else str(content.get("publisher", "")),
                summary=content.get("summary") or "",
                published_at=published_at,
            )
        )
        existing_urls.add(url)
        added += 1
    db.flush()
    return added


def run_pipeline(db: Session, symbols: list[str] | None = None) -> dict:
    """Haal alles op voor de (deel)watchlist; fouten per symbool stoppen de rest niet."""
    items = [i for i in load_watchlist() if symbols is None or i.symbol in symbols]
    stats = {"symbols": len(items), "price_bars": 0, "fundamentals": 0, "news_items": 0, "fx_rates": 0, "errors": []}
    try:
        stats["fx_rates"] = ingest_fx(db)
    except Exception as exc:
        logger.warning("FX-ingestie mislukt: %s", exc)
        stats["errors"].append(f"FX: {exc}")
    for item in items:
        try:
            stats["price_bars"] += ingest_prices(db, item)
            if ingest_fundamentals(db, item):
                stats["fundamentals"] += 1
            stats["news_items"] += ingest_news(db, item)
        except Exception as exc:  # externe bron; één kapot symbool mag de run niet breken
            logger.warning("ingestie van %s mislukt: %s", item.symbol, exc)
            stats["errors"].append(f"{item.symbol}: {exc}")
    record(
        db, "pipeline_run", "system",
        f"pipeline: {stats['price_bars']} koersdagen, {stats['fundamentals']} fundamentals, "
        f"{stats['news_items']} nieuwsitems, {len(stats['errors'])} fouten",
        payload=stats,
    )
    db.commit()
    return stats
