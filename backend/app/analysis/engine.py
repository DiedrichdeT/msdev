"""Analyse-engine: genereert per aandeel een concreet voorstel via de Anthropic API.

Het LLM krijgt koersgeschiedenis (samengevat), fundamentals, recent nieuws en de
actuele portefeuillestand, en levert gestructureerde output (kop/verkoop/houd,
aantal, timing, rationale, confidence). Daarna toetst de deterministische
risk-engine het voorstel; pas als die akkoord is wordt het zichtbaar in het
dashboard (status pending_approval). Alles wordt geauditeerd.
"""
import logging
import statistics

import anthropic
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.log import record
from app.config import get_settings
from app.models import Fundamental, NewsItem, PriceBar, Position, Proposal, ProposalStatus
from app.portfolio import MissingFxRateError, build_portfolio_state, to_eur
from app.risk.engine import RiskLimits, evaluate_proposal
from app.watchlist import WatchlistItem, load_watchlist

logger = logging.getLogger(__name__)


class ProposalOutput(BaseModel):
    """Gestructureerde output die het model moet leveren."""
    action: str = Field(description="Exact één van: buy, sell, hold")
    quantity: int = Field(description="Aantal aandelen (0 bij hold)")
    time_horizon: str = Field(description="Timing/periode, bv. 'direct, horizon 6-12 maanden'")
    rationale: str = Field(description="Wat/hoe/waarom in 3-6 zinnen, begrijpelijk voor een niet-professionele belegger, in het Nederlands")
    confidence: float = Field(description="Vertrouwen in dit voorstel, 0.0 tot 1.0")


SYSTEM_PROMPT = """Je bent een voorzichtige, langetermijn-georiënteerde beleggingsanalist voor een \
particuliere belegger met weinig handelservaring en een gebalanceerd risicoprofiel.

Je taak: geef per aandeel één concreet voorstel (buy/sell/hold) met aantal, timing, \
rationale en confidence. Regels:
- Doe geen aannames over data die je niet hebt gekregen; noem onzekerheid expliciet in de rationale.
- Harde risicolimieten worden na jou afgedwongen door een aparte risk-engine: maximaal \
{max_position_pct:.0%} van de portefeuillewaarde per positie, maximaal {max_sector_pct:.0%} per sector, \
geen aankopen boven de beschikbare cash, geen short posities. Stel aantallen voor die daar ruim binnen blijven.
- Bij twijfel of onvoldoende data: adviseer hold met quantity 0.
- Wees concreet: bij buy/sell een realistisch aantal hele aandelen passend bij de portefeuille.
- Schrijf de rationale in het Nederlands."""


def _price_summary(db: Session, symbol: str) -> dict | None:
    bars = db.execute(
        select(PriceBar).where(PriceBar.symbol == symbol).order_by(PriceBar.bar_date.desc()).limit(260)
    ).scalars().all()
    if not bars:
        return None
    bars = list(reversed(bars))
    closes = [b.close for b in bars]
    last = closes[-1]

    def ret(days: int) -> float | None:
        if len(closes) <= days:
            return None
        return (last - closes[-1 - days]) / closes[-1 - days]

    daily_returns = [(b - a) / a for a, b in zip(closes[:-1], closes[1:]) if a]
    return {
        "laatste_koers": round(last, 2),
        "datum": bars[-1].bar_date.isoformat(),
        "rendement_1m": ret(21),
        "rendement_3m": ret(63),
        "rendement_6m": ret(126),
        "rendement_12m": ret(252),
        "hoogste_52w": round(max(closes), 2),
        "laagste_52w": round(min(closes), 2),
        "volatiliteit_dagelijks": round(statistics.stdev(daily_returns), 4) if len(daily_returns) > 2 else None,
    }


def _fundamentals_summary(db: Session, symbol: str) -> dict | None:
    f = db.execute(
        select(Fundamental).where(Fundamental.symbol == symbol).order_by(Fundamental.fetched_at.desc()).limit(1)
    ).scalar_one_or_none()
    if f is None:
        return None
    return {
        "marktkapitalisatie": f.market_cap,
        "koers_winst": f.trailing_pe,
        "koers_winst_verwacht": f.forward_pe,
        "dividendrendement": f.dividend_yield,
        "omzetgroei": f.revenue_growth,
        "winstmarge": f.profit_margin,
        "analisten_koersdoel": f.analyst_target_price,
    }


def _news_summary(db: Session, symbol: str) -> list[dict]:
    items = db.execute(
        select(NewsItem).where(NewsItem.symbol == symbol).order_by(NewsItem.published_at.desc()).limit(8)
    ).scalars().all()
    return [
        {"titel": n.title, "datum": n.published_at.isoformat() if n.published_at else None, "samenvatting": (n.summary or "")[:300]}
        for n in items
    ]


def _build_context(db: Session, item: WatchlistItem) -> dict:
    settings = get_settings()
    state = build_portfolio_state(db)
    position = db.get(Position, item.symbol)
    return {
        "aandeel": {"symbool": item.symbol, "naam": item.name, "sector": item.sector, "regio": item.region, "valuta": item.currency},
        "koersdata": _price_summary(db, item.symbol),
        "fundamentals": _fundamentals_summary(db, item.symbol),
        "nieuws": _news_summary(db, item.symbol),
        "portefeuille": {
            "cash": round(state.cash, 2),
            "totale_waarde": round(state.total_value, 2),
            "huidige_positie_in_dit_aandeel": {
                "aantal": position.quantity if position else 0,
                "gemiddelde_kostprijs": position.avg_cost if position else None,
            },
            "posities": {s: round(v, 2) for s, v in state.position_values.items()},
            "sectorverdeling": {s: round(v, 2) for s, v in state.sector_values.items()},
        },
        "risicolimieten": {
            "max_positie_pct": settings.risk_max_position_pct,
            "max_sector_pct": settings.risk_max_sector_pct,
            "leverage": "verboden",
            "short": "verboden",
        },
    }


def generate_proposal(db: Session, symbol: str) -> Proposal:
    """Genereer één voorstel, toets het aan de risk-engine en sla alles op."""
    settings = get_settings()
    item = next((i for i in load_watchlist() if i.symbol == symbol), None)
    if item is None:
        raise ValueError(f"{symbol} staat niet op de watchlist")

    context = _build_context(db, item)
    if context["koersdata"] is None:
        raise ValueError(f"geen koersdata voor {symbol}; draai eerst de data-pipeline")

    import json

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    system = SYSTEM_PROMPT.format(
        max_position_pct=settings.risk_max_position_pct,
        max_sector_pct=settings.risk_max_sector_pct,
    )
    response = client.messages.parse(
        model=settings.anthropic_model,
        max_tokens=16000,
        thinking={"type": "adaptive"},
        system=system,
        messages=[{
            "role": "user",
            "content": "Analyseer dit aandeel en geef je voorstel.\n\n" + json.dumps(context, ensure_ascii=False, default=str),
        }],
        output_format=ProposalOutput,
    )
    output: ProposalOutput = response.parsed_output
    action = output.action.strip().lower()
    if action not in ("buy", "sell", "hold"):
        raise ValueError(f"ongeldige actie van het model: {output.action!r}")
    quantity = max(0, int(output.quantity)) if action != "hold" else 0
    confidence = min(1.0, max(0.0, float(output.confidence)))

    proposal = Proposal(
        symbol=symbol,
        action=action,
        quantity=quantity,
        time_horizon=output.time_horizon,
        rationale=output.rationale,
        confidence=confidence,
        reference_price=context["koersdata"]["laatste_koers"],
        model=settings.anthropic_model,
        analysis_context=context,
        status=ProposalStatus.pending_risk,
    )
    db.add(proposal)
    db.flush()
    record(
        db, "proposal_generated", "llm",
        f"{symbol}: {action} {quantity} (confidence {confidence:.2f})",
        entity_type="proposal", entity_id=str(proposal.id),
        payload={"action": action, "quantity": quantity, "confidence": confidence},
    )

    # Deterministische toets — bindend, het LLM kan dit niet overschrijven.
    # Prijs naar EUR: cash en limieten zijn in EUR (zie ADR-006).
    try:
        price_eur = to_eur(db, proposal.reference_price, item.currency)
    except MissingFxRateError:
        price_eur = None  # risk-engine blokkeert dan op price_known
    result = evaluate_proposal(
        action=action,
        symbol=symbol,
        quantity=quantity,
        price=price_eur,
        sector=item.sector,
        state=build_portfolio_state(db),
        limits=RiskLimits(
            max_position_pct=settings.risk_max_position_pct,
            max_sector_pct=settings.risk_max_sector_pct,
        ),
        watchlist={i.symbol for i in load_watchlist()},
    )
    proposal.risk_notes = result.summary()
    if not result.approved:
        proposal.status = ProposalStatus.rejected_risk
    elif action == "hold":
        proposal.status = ProposalStatus.noop
    else:
        proposal.status = ProposalStatus.pending_approval
    record(
        db, "risk_check", "risk",
        f"voorstel {proposal.id} ({symbol}): {'akkoord' if result.approved else 'GEBLOKKEERD'} -> {proposal.status.value}",
        entity_type="proposal", entity_id=str(proposal.id),
        payload={"checks": [{"name": c.name, "passed": c.passed, "detail": c.detail} for c in result.checks]},
    )
    db.commit()
    return proposal


def run_analysis(db: Session, symbols: list[str] | None = None) -> dict:
    items = [i for i in load_watchlist() if symbols is None or i.symbol in symbols]
    stats = {"generated": 0, "pending_approval": 0, "rejected_risk": 0, "hold": 0, "errors": []}
    for item in items:
        try:
            proposal = generate_proposal(db, item.symbol)
            stats["generated"] += 1
            if proposal.status == ProposalStatus.pending_approval:
                stats["pending_approval"] += 1
            elif proposal.status == ProposalStatus.rejected_risk:
                stats["rejected_risk"] += 1
            elif proposal.status == ProposalStatus.noop:
                stats["hold"] += 1
        except Exception as exc:
            logger.warning("analyse van %s mislukt: %s", item.symbol, exc)
            db.rollback()
            stats["errors"].append(f"{item.symbol}: {exc}")
    return stats
