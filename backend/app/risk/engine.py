"""Deterministische risk-guardrails.

Elke check is een pure functie over de voorgestelde order en de actuele
portefeuillestand. Het LLM levert alleen input; de uitkomst hier is bindend.
Een voorstel dat één check faalt wordt rejected_risk en is nooit uitvoerbaar.

Harde, niet-configureerbare regels:
  - geen leverage/margin: een koop mag nooit meer kosten dan de beschikbare cash
  - geen short posities: een verkoop mag nooit groter zijn dan de huidige positie

Configureerbare limieten (defaults = gebalanceerd profiel, zie config.py):
  - max positiegrootte als fractie van de totale portefeuillewaarde
  - max sectorgewicht als fractie van de totale portefeuillewaarde
"""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class RiskLimits:
    max_position_pct: float = 0.12
    max_sector_pct: float = 0.30


@dataclass(frozen=True)
class PortfolioState:
    cash: float
    position_qty: dict[str, float] = field(default_factory=dict)
    position_values: dict[str, float] = field(default_factory=dict)
    sector_values: dict[str, float] = field(default_factory=dict)

    @property
    def total_value(self) -> float:
        return self.cash + sum(self.position_values.values())


@dataclass(frozen=True)
class RiskCheck:
    name: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class RiskResult:
    approved: bool
    checks: list[RiskCheck]

    @property
    def violations(self) -> list[RiskCheck]:
        return [c for c in self.checks if not c.passed]

    def summary(self) -> str:
        if self.approved:
            return "Alle risk-checks geslaagd: " + "; ".join(c.detail for c in self.checks)
        return "Geblokkeerd door risk-engine: " + "; ".join(c.detail for c in self.violations)


def evaluate_proposal(
    action: str,
    symbol: str,
    quantity: int,
    price: float | None,
    sector: str | None,
    state: PortfolioState,
    limits: RiskLimits,
    watchlist: set[str],
) -> RiskResult:
    checks: list[RiskCheck] = []

    def check(name: str, passed: bool, detail: str) -> None:
        checks.append(RiskCheck(name=name, passed=passed, detail=detail))

    check(
        "known_action",
        action in ("buy", "sell", "hold"),
        f"actie '{action}'" + ("" if action in ("buy", "sell", "hold") else " is onbekend"),
    )
    check(
        "in_watchlist",
        symbol in watchlist,
        f"{symbol} " + ("staat op de watchlist" if symbol in watchlist else "staat NIET op de watchlist"),
    )

    if action == "hold":
        # Geen order, dus geen positie-/cash-checks nodig.
        return RiskResult(approved=all(c.passed for c in checks), checks=checks)

    check(
        "positive_whole_quantity",
        isinstance(quantity, int) and quantity > 0,
        f"aantal {quantity} " + ("is geldig" if isinstance(quantity, int) and quantity > 0 else "moet een positief geheel getal zijn"),
    )
    check(
        "price_known",
        price is not None and price > 0,
        "referentieprijs bekend" if price and price > 0 else "geen geldige referentieprijs beschikbaar",
    )
    if not all(c.passed for c in checks):
        return RiskResult(approved=False, checks=checks)

    assert price is not None
    order_value = quantity * price
    total = state.total_value

    if action == "sell":
        held = state.position_qty.get(symbol, 0)
        check(
            "no_short_selling",
            quantity <= held,
            f"verkoop {quantity} vs positie {held:g} stuks"
            + ("" if quantity <= held else " — short gaan is niet toegestaan"),
        )
        return RiskResult(approved=all(c.passed for c in checks), checks=checks)

    # action == "buy"
    check(
        "no_leverage",
        order_value <= state.cash,
        f"orderwaarde {order_value:,.2f} vs cash {state.cash:,.2f}"
        + ("" if order_value <= state.cash else " — kopen op marge is niet toegestaan"),
    )

    new_position_value = state.position_values.get(symbol, 0.0) + order_value
    position_pct = new_position_value / total if total > 0 else 1.0
    check(
        "max_position_size",
        position_pct <= limits.max_position_pct,
        f"positie {symbol} wordt {position_pct:.1%} van portefeuille (limiet {limits.max_position_pct:.0%})",
    )

    if sector is None:
        check("sector_known", False, f"sector van {symbol} onbekend — spreidingscheck niet mogelijk")
    else:
        new_sector_value = state.sector_values.get(sector, 0.0) + order_value
        sector_pct = new_sector_value / total if total > 0 else 1.0
        check(
            "max_sector_weight",
            sector_pct <= limits.max_sector_pct,
            f"sector {sector} wordt {sector_pct:.1%} van portefeuille (limiet {limits.max_sector_pct:.0%})",
        )

    return RiskResult(approved=all(c.passed for c in checks), checks=checks)
