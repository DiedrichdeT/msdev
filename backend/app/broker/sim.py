"""Gesimuleerde broker: vult orders direct op de laatst bekende slotkoers.

Default backend zodat het hele systeem lokaal draait zonder IB Gateway.
Zelfde interface als de IBKR-backend; wisselen is één env-variabele.
"""
import uuid

from sqlalchemy.orm import Session

from app.broker.base import OrderResult
from app.portfolio import latest_price


class SimBroker:
    name = "sim"

    def __init__(self, db: Session):
        self._db = db

    def place_market_order(self, symbol: str, side: str, quantity: int, currency: str) -> OrderResult:
        price = latest_price(self._db, symbol)
        if price is None:
            return OrderResult(status="error", detail=f"geen koersdata voor {symbol}; draai eerst de data-pipeline")
        return OrderResult(
            status="filled",
            fill_price=price,
            broker_order_id=f"sim-{uuid.uuid4().hex[:12]}",
            detail=f"gesimuleerde fill op laatste slotkoers {price}",
        )
