"""Tests voor de paper-trading lockout: live kan nooit per ongeluk aan staan."""
import pytest

from app.broker.safety import LIVE_ACK_PHRASE, TradingModeError, require_trading_mode
from app.config import Settings


def make_settings(**overrides) -> Settings:
    defaults = dict(trading_mode="paper", live_trading_ack="", broker_backend="sim",
                    ibkr_host="127.0.0.1", ibkr_port=4002)
    defaults.update(overrides)
    return Settings(_env_file=None, **defaults)


def test_default_is_paper():
    assert require_trading_mode(make_settings()) == "paper"


def test_paper_with_ibkr_paper_port_ok():
    settings = make_settings(broker_backend="ibkr", ibkr_port=4002)
    assert require_trading_mode(settings) == "paper"
    settings = make_settings(broker_backend="ibkr", ibkr_port=7497)
    assert require_trading_mode(settings) == "paper"


def test_paper_mode_refuses_live_ports():
    for port in (4001, 7496):
        settings = make_settings(broker_backend="ibkr", ibkr_port=port)
        with pytest.raises(TradingModeError):
            require_trading_mode(settings)


def test_live_without_ack_is_blocked():
    settings = make_settings(trading_mode="live", broker_backend="ibkr", ibkr_port=4001)
    with pytest.raises(TradingModeError):
        require_trading_mode(settings)


def test_live_with_wrong_ack_is_blocked():
    settings = make_settings(trading_mode="live", live_trading_ack="ja doe maar",
                             broker_backend="ibkr", ibkr_port=4001)
    with pytest.raises(TradingModeError):
        require_trading_mode(settings)


def test_live_with_ack_but_paper_port_is_blocked():
    settings = make_settings(trading_mode="live", live_trading_ack=LIVE_ACK_PHRASE,
                             broker_backend="ibkr", ibkr_port=4002)
    with pytest.raises(TradingModeError):
        require_trading_mode(settings)


def test_live_with_sim_backend_is_blocked():
    settings = make_settings(trading_mode="live", live_trading_ack=LIVE_ACK_PHRASE,
                             broker_backend="sim", ibkr_port=4001)
    with pytest.raises(TradingModeError):
        require_trading_mode(settings)


def test_unknown_mode_is_blocked():
    with pytest.raises(TradingModeError):
        require_trading_mode(make_settings(trading_mode="test"))


def test_fully_deliberate_live_config_is_allowed():
    """Alle drie sloten bewust omgezet -> live. Dit verandert niets in deze sessie;
    het bevestigt alleen dat de bedoelde route bestaat."""
    settings = make_settings(trading_mode="live", live_trading_ack=LIVE_ACK_PHRASE,
                             broker_backend="ibkr", ibkr_port=4001)
    assert require_trading_mode(settings) == "live"
