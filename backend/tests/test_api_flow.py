"""Integratietest: goedkeur-flow van voorstel tot uitgevoerde (gesimuleerde) order.

Draait op SQLite zodat er geen Postgres nodig is; de applicatiecode is identiek.
"""
import datetime as dt
import os

import pytest


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/test.db")
    monkeypatch.setenv("BROKER_BACKEND", "sim")
    monkeypatch.setenv("TRADING_MODE", "paper")
    # reset gecachte settings/engine
    import app.config, app.db
    app.config.get_settings.cache_clear()
    app.db._engine = None
    app.db._SessionLocal = None

    from fastapi.testclient import TestClient
    from app.main import app as fastapi_app
    with TestClient(fastapi_app) as c:
        yield c


def _seed_proposal(action="buy", quantity=10, price=100.0):
    from app.db import get_sessionmaker
    from app.models import PriceBar, Proposal, ProposalStatus

    with get_sessionmaker()() as db:
        db.add(PriceBar(symbol="AAPL", bar_date=dt.date.today(), open=price, high=price,
                        low=price, close=price, volume=1e6))
        proposal = Proposal(symbol="AAPL", action=action, quantity=quantity,
                            rationale="test", confidence=0.8, reference_price=price,
                            status=ProposalStatus.pending_approval)
        db.add(proposal)
        db.commit()
        return proposal.id


def test_health_and_status(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    status = client.get("/api/admin/status").json()
    assert status["trading_mode"] == "paper"
    assert status["broker_backend"] == "sim"


def test_portfolio_starts_with_cash_only(client):
    data = client.get("/api/portfolio").json()
    assert data["cash"] == 100000.0
    assert data["positions"] == []


def test_approve_executes_sim_order_and_updates_portfolio(client):
    pid = _seed_proposal(action="buy", quantity=10, price=100.0)
    resp = client.post(f"/api/proposals/{pid}/approve")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["order_status"] == "filled"
    assert body["fill_price"] == 100.0
    assert body["proposal"]["status"] == "executed"

    portfolio = client.get("/api/portfolio").json()
    assert portfolio["cash"] == 99000.0
    assert portfolio["positions"][0]["symbol"] == "AAPL"
    assert portfolio["positions"][0]["quantity"] == 10

    # audit-trail bevat goedkeuring en fill
    events = client.get("/api/audit").json()
    types = [e["event_type"] for e in events]
    assert "proposal_approved" in types
    assert "order_filled" in types


def test_reject_does_not_touch_portfolio(client):
    pid = _seed_proposal()
    resp = client.post(f"/api/proposals/{pid}/reject")
    assert resp.status_code == 200
    assert resp.json()["status"] == "rejected"
    assert client.get("/api/portfolio").json()["cash"] == 100000.0


def test_double_approve_is_blocked(client):
    pid = _seed_proposal()
    assert client.post(f"/api/proposals/{pid}/approve").status_code == 200
    assert client.post(f"/api/proposals/{pid}/approve").status_code == 409


def test_approve_of_risk_rejected_proposal_is_blocked(client):
    from app.db import get_sessionmaker
    from app.models import Proposal, ProposalStatus

    with get_sessionmaker()() as db:
        p = Proposal(symbol="AAPL", action="buy", quantity=99999, rationale="x",
                     confidence=0.9, status=ProposalStatus.rejected_risk)
        db.add(p)
        db.commit()
        pid = p.id
    assert client.post(f"/api/proposals/{pid}/approve").status_code == 409
