"""Tests voor de deterministische risk-guardrails (spec: max positie, geen leverage,
geen short, sectorspreiding, watchlist-check)."""
import pytest

from app.risk.engine import PortfolioState, RiskLimits, evaluate_proposal

LIMITS = RiskLimits(max_position_pct=0.12, max_sector_pct=0.30)
WATCHLIST = {"ASML.AS", "AAPL", "SHELL.AS", "MSFT", "NVDA"}


def make_state(cash=100_000.0, qty=None, values=None, sectors=None):
    return PortfolioState(
        cash=cash,
        position_qty=qty or {},
        position_values=values or {},
        sector_values=sectors or {},
    )


def test_buy_within_all_limits_is_approved():
    result = evaluate_proposal("buy", "ASML.AS", 10, 600.0, "Technology", make_state(), LIMITS, WATCHLIST)
    assert result.approved
    assert not result.violations


def test_buy_exceeding_cash_is_blocked_no_leverage():
    # 200 * 600 = 120.000 > 100.000 cash
    result = evaluate_proposal("buy", "ASML.AS", 200, 600.0, "Technology", make_state(), LIMITS, WATCHLIST)
    assert not result.approved
    assert any(c.name == "no_leverage" for c in result.violations)


def test_buy_exceeding_position_limit_is_blocked():
    # totale waarde 100k; 25 * 600 = 15.000 = 15% > 12%
    result = evaluate_proposal("buy", "ASML.AS", 25, 600.0, "Technology", make_state(), LIMITS, WATCHLIST)
    assert not result.approved
    assert any(c.name == "max_position_size" for c in result.violations)


def test_buy_counts_existing_position_towards_limit():
    # bestaande positie 8k + koop 5k = 13k = 13% van 100k totaal > 12%
    state = make_state(cash=92_000, qty={"ASML.AS": 13}, values={"ASML.AS": 8_000}, sectors={"Technology": 8_000})
    result = evaluate_proposal("buy", "ASML.AS", 8, 625.0, "Technology", state, LIMITS, WATCHLIST)
    assert not result.approved
    assert any(c.name == "max_position_size" for c in result.violations)


def test_buy_exceeding_sector_limit_is_blocked():
    # sector Technology heeft al 25k; koop 10k erbij = 35k = 35% van 100k > 30%
    state = make_state(
        cash=75_000,
        qty={"MSFT": 30, "NVDA": 100},
        values={"MSFT": 12_000, "NVDA": 13_000},
        sectors={"Technology": 25_000},
    )
    result = evaluate_proposal("buy", "AAPL", 50, 200.0, "Technology", state, LIMITS, WATCHLIST)
    assert not result.approved
    assert any(c.name == "max_sector_weight" for c in result.violations)


def test_sector_limit_only_counts_own_sector():
    state = make_state(
        cash=75_000,
        qty={"SHELL.AS": 800},
        values={"SHELL.AS": 25_000},
        sectors={"Energy": 25_000},
    )
    result = evaluate_proposal("buy", "AAPL", 50, 200.0, "Technology", state, LIMITS, WATCHLIST)
    assert result.approved


def test_sell_more_than_held_is_blocked_no_short():
    state = make_state(qty={"AAPL": 10}, values={"AAPL": 2_000}, sectors={"Technology": 2_000})
    result = evaluate_proposal("sell", "AAPL", 15, 200.0, "Technology", state, LIMITS, WATCHLIST)
    assert not result.approved
    assert any(c.name == "no_short_selling" for c in result.violations)


def test_sell_without_any_position_is_blocked():
    result = evaluate_proposal("sell", "AAPL", 1, 200.0, "Technology", make_state(), LIMITS, WATCHLIST)
    assert not result.approved


def test_sell_within_position_is_approved():
    state = make_state(qty={"AAPL": 10}, values={"AAPL": 2_000}, sectors={"Technology": 2_000})
    result = evaluate_proposal("sell", "AAPL", 10, 200.0, "Technology", state, LIMITS, WATCHLIST)
    assert result.approved


def test_hold_is_approved_without_order_checks():
    result = evaluate_proposal("hold", "AAPL", 0, None, "Technology", make_state(), LIMITS, WATCHLIST)
    assert result.approved


def test_unknown_symbol_is_blocked():
    result = evaluate_proposal("buy", "GAMESTOP", 1, 20.0, "Consumer", make_state(), LIMITS, WATCHLIST)
    assert not result.approved
    assert any(c.name == "in_watchlist" for c in result.violations)


def test_unknown_action_is_blocked():
    result = evaluate_proposal("yolo", "AAPL", 1, 20.0, "Technology", make_state(), LIMITS, WATCHLIST)
    assert not result.approved


def test_zero_or_negative_quantity_is_blocked():
    for qty in (0, -5):
        result = evaluate_proposal("buy", "AAPL", qty, 200.0, "Technology", make_state(), LIMITS, WATCHLIST)
        assert not result.approved


def test_missing_price_is_blocked():
    result = evaluate_proposal("buy", "AAPL", 5, None, "Technology", make_state(), LIMITS, WATCHLIST)
    assert not result.approved
    assert any(c.name == "price_known" for c in result.violations)


def test_unknown_sector_blocks_buy():
    result = evaluate_proposal("buy", "AAPL", 5, 200.0, None, make_state(), LIMITS, WATCHLIST)
    assert not result.approved
    assert any(c.name == "sector_known" for c in result.violations)
