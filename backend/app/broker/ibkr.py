"""Interactive Brokers via ib_async, tegen IB Gateway of TWS in paper-modus.

Verbindingsgegevens komen uit de configuratie; safety.require_trading_mode()
is al aangeroepen vóór dit object wordt gebouwd (zie executor.py) en de
poortcheck daar garandeert dat we in paper-modus nooit een live-poort raken.
"""
from app.broker.base import OrderResult
from app.config import Settings

# Euronext/Xetra-suffixen -> (IBKR-symbool zonder suffix, primaryExchange)
_EXCHANGE_BY_SUFFIX = {
    "AS": "AEB",   # Euronext Amsterdam
    "DE": "IBIS",  # Xetra
    "PA": "SBF",   # Euronext Parijs
}


def to_ibkr_contract_args(symbol: str, currency: str) -> dict:
    if "." in symbol:
        base, suffix = symbol.rsplit(".", 1)
        exchange = _EXCHANGE_BY_SUFFIX.get(suffix)
        if exchange is None:
            raise ValueError(f"onbekende beurs-suffix in symbool {symbol}")
        return {"symbol": base, "exchange": "SMART", "primaryExchange": exchange, "currency": currency}
    # VS-symbolen; IBKR gebruikt spatie i.p.v. streepje voor share classes (BRK-B -> BRK B)
    return {"symbol": symbol.replace("-", " "), "exchange": "SMART", "currency": currency}


class IBKRBroker:
    name = "ibkr"

    def __init__(self, settings: Settings):
        self._settings = settings

    def place_market_order(self, symbol: str, side: str, quantity: int, currency: str) -> OrderResult:
        from ib_async import IB, MarketOrder, Stock

        ib = IB()
        try:
            ib.connect(
                self._settings.ibkr_host,
                self._settings.ibkr_port,
                clientId=self._settings.ibkr_client_id,
                timeout=15,
            )
            contract = Stock(**to_ibkr_contract_args(symbol, currency))
            qualified = ib.qualifyContracts(contract)
            if not qualified:
                return OrderResult(status="error", detail=f"contract voor {symbol} niet gevonden bij IBKR")
            order = MarketOrder("BUY" if side == "buy" else "SELL", quantity)
            trade = ib.placeOrder(qualified[0], order)
            ib.sleep(5)  # geef de paper-omgeving even om te vullen
            status = trade.orderStatus.status
            if status == "Filled":
                return OrderResult(
                    status="filled",
                    fill_price=trade.orderStatus.avgFillPrice,
                    broker_order_id=str(trade.order.orderId),
                    detail="gevuld via IBKR paper",
                )
            return OrderResult(
                status="error",
                broker_order_id=str(trade.order.orderId),
                detail=f"order niet (volledig) gevuld binnen wachttijd; IBKR-status: {status}",
            )
        except (ConnectionRefusedError, TimeoutError, OSError) as exc:
            return OrderResult(
                status="error",
                detail=f"geen verbinding met IB Gateway op {self._settings.ibkr_host}:{self._settings.ibkr_port} ({exc})",
            )
        finally:
            if ib.isConnected():
                ib.disconnect()
