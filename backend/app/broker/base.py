from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class OrderResult:
    status: str  # "filled" | "rejected" | "error"
    fill_price: float | None = None
    broker_order_id: str = ""
    detail: str = ""


class Broker(Protocol):
    name: str

    def place_market_order(self, symbol: str, side: str, quantity: int, currency: str) -> OrderResult:
        ...
