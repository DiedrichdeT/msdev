"""Paper-trading lockout.

Live handelen kan NOOIT per ongeluk aan staan. Daarvoor gelden drie
onafhankelijke sloten, die alle drie tegelijk bewust omgezet moeten worden
(buiten de applicatie om, in de omgeving/Key Vault):

  1. TRADING_MODE moet exact "live" zijn (default is "paper").
  2. LIVE_TRADING_ACK moet exact de frase LIVE_ACK_PHRASE bevatten.
  3. Bij IBKR moet de poort passen bij de modus: paper-modus weigert
     verbinding met live-poorten (7496/4001) en live-modus weigert
     paper-poorten (7497/4002). Een half-omgezette configuratie faalt dus.

Elke orderroute MOET eerst require_trading_mode() aanroepen. De functie
retourneert de geverifieerde modus of gooit TradingModeError.
"""
from app.config import Settings

LIVE_ACK_PHRASE = "IK BEGRIJP DE RISICO'S EN SCHAKEL BEWUST LIVE TRADING IN"

IBKR_PAPER_PORTS = {7497, 4002}
IBKR_LIVE_PORTS = {7496, 4001}


class TradingModeError(RuntimeError):
    pass


def require_trading_mode(settings: Settings) -> str:
    mode = settings.trading_mode

    if mode == "paper":
        if settings.broker_backend == "ibkr" and settings.ibkr_port in IBKR_LIVE_PORTS:
            raise TradingModeError(
                f"TRADING_MODE=paper maar IBKR_PORT={settings.ibkr_port} is een live-poort. "
                "Verbinding geweigerd; gebruik poort 7497 (TWS paper) of 4002 (Gateway paper)."
            )
        return "paper"

    if mode == "live":
        if settings.live_trading_ack != LIVE_ACK_PHRASE:
            raise TradingModeError(
                "TRADING_MODE=live maar LIVE_TRADING_ACK ontbreekt of is onjuist. "
                "Live trading blijft geblokkeerd."
            )
        if settings.broker_backend != "ibkr":
            raise TradingModeError("Live trading kan alleen via de IBKR-backend.")
        if settings.ibkr_port in IBKR_PAPER_PORTS:
            raise TradingModeError(
                f"TRADING_MODE=live maar IBKR_PORT={settings.ibkr_port} is een paper-poort. "
                "Inconsistente configuratie; verbinding geweigerd."
            )
        return "live"

    raise TradingModeError(f"Onbekende TRADING_MODE '{mode}'; toegestaan: paper, live.")
