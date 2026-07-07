"""Unit-tests voor apply_fill-invarianten, EUR-omrekening en de IBKR-contractmapping."""
import datetime as dt

import pytest

from app.broker.ibkr import to_ibkr_contract_args


# ---- contractmapping (geen verbinding nodig) ----

def test_amsterdam_suffix_maps_to_aeb():
    args = to_ibkr_contract_args("ASML.AS", "EUR")
    assert args == {"symbol": "ASML", "exchange": "SMART", "primaryExchange": "AEB", "currency": "EUR"}


def test_xetra_and_paris_suffixes():
    assert to_ibkr_contract_args("SAP.DE", "EUR")["primaryExchange"] == "IBIS"
    assert to_ibkr_contract_args("MC.PA", "EUR")["primaryExchange"] == "SBF"


def test_us_share_class_uses_space():
    args = to_ibkr_contract_args("BRK-B", "USD")
    assert args["symbol"] == "BRK B"
    assert "primaryExchange" not in args


def test_unknown_suffix_raises():
    with pytest.raises(ValueError):
        to_ibkr_contract_args("XXX.LL", "EUR")


# ---- apply_fill-invarianten en FX (SQLite) ----

@pytest.fixture()
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/pf.db")
    import app.config, app.db
    app.config.get_settings.cache_clear()
    app.db._engine = None
    app.db._SessionLocal = None

    from app.db import get_engine, get_sessionmaker
    from app.models import Base, CashBalance, FxRate

    Base.metadata.create_all(get_engine())
    with get_sessionmaker()() as session:
        session.add(CashBalance(id=1, amount=10_000.0, currency="EUR"))
        session.add(FxRate(pair="EURUSD", rate_date=dt.date.today(), rate=1.25))
        session.commit()
    with get_sessionmaker()() as session:
        yield session


def test_to_eur_converts_usd(db):
    from app.portfolio import to_eur
    assert to_eur(db, 125.0, "USD") == pytest.approx(100.0)
    assert to_eur(db, 42.0, "EUR") == 42.0


def test_to_eur_without_rate_raises(db):
    from app.models import FxRate
    from app.portfolio import MissingFxRateError, to_eur
    db.query(FxRate).delete()
    db.flush()
    with pytest.raises(MissingFxRateError):
        to_eur(db, 1.0, "USD")


def test_apply_fill_buy_refuses_negative_cash(db):
    from app.portfolio import apply_fill
    with pytest.raises(RuntimeError, match="invariant"):
        apply_fill(db, "ASML.AS", "buy", 100, 600.0, "EUR")  # 60k > 10k cash


def test_apply_fill_sell_refuses_short(db):
    from app.portfolio import apply_fill
    with pytest.raises(RuntimeError, match="invariant"):
        apply_fill(db, "ASML.AS", "sell", 1, 600.0, "EUR")


def test_apply_fill_buy_and_sell_roundtrip(db):
    from app.models import CashBalance
    from app.portfolio import apply_fill
    apply_fill(db, "AAPL", "buy", 10, 125.0, "USD")   # 1250 USD = 1000 EUR
    assert db.get(CashBalance, 1).amount == pytest.approx(9_000.0)
    apply_fill(db, "AAPL", "sell", 10, 125.0, "USD")
    assert db.get(CashBalance, 1).amount == pytest.approx(10_000.0)
