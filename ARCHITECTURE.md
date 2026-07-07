# Architectuur — AI Trading Advisor

Persoonlijke AI trading-adviseur: haalt marktdata op, laat Claude per aandeel een
voorstel genereren, toetst dat deterministisch aan harde risicolimieten, en voert
pas uit na expliciete menselijke goedkeuring — uitsluitend in paper-trading modus.

## Overzicht

```
                ┌─────────────────────────────────────────────────┐
                │                FastAPI backend                  │
 yfinance ────▶ │ data/ingest.py   koersen, fundamentals, nieuws  │
                │        │                                        │
 Anthropic ───▶ │ analysis/engine.py  voorstel per aandeel (LLM)  │
   API          │        │                                        │
                │ risk/engine.py   deterministische guardrails    │
                │        │  (bindend; LLM kan niet overschrijven) │
                │        ▼                                        │
 React ◀──────▶ │ api/…  voorstellen: pending_approval            │
 dashboard      │        │  approve/reject door gebruiker         │
                │        ▼                                        │
 IB Gateway ◀── │ broker/executor.py  na require_trading_mode()   │
 (paper)        │ audit/log.py   elk event vastgelegd             │
                └───────────────────┬─────────────────────────────┘
                                    ▼
                              PostgreSQL
```

## Componenten (backend/app/)

| Map/bestand | Verantwoordelijkheid |
|---|---|
| `config.py` | Alle configuratie via env (.env lokaal, Key Vault in Azure) |
| `watchlist.yaml` / `watchlist.py` | Configureerbare watchlist (~28 large-caps NL/EU/VS); sector is hier de bron van waarheid voor de spreidingscheck |
| `data/ingest.py` | Idempotente ingestie: 1 jaar dagkoersen, fundamentals-snapshot, laatste nieuws per symbool (yfinance, geen API-key nodig) |
| `analysis/engine.py` | Bouwt per aandeel een compacte context (koerssamenvatting, fundamentals, nieuws, portefeuillestand, risicolimieten) en vraagt Claude om gestructureerde output (`messages.parse` + Pydantic-schema): actie, aantal, timing, rationale (NL), confidence |
| `risk/engine.py` | Pure, deterministische checks: max positie-%, max sector-%, geen leverage (koop ≤ cash), geen short (verkoop ≤ positie), hele aantallen, symbool op watchlist. Faalt één check → status `rejected_risk`, nooit uitvoerbaar |
| `broker/safety.py` | Paper-lockout met drie onafhankelijke sloten (zie ADR-004) |
| `broker/sim.py` / `broker/ibkr.py` | Sim-backend (fill op laatste slotkoers, default) en IBKR via ib_async (Gateway/TWS paper) |
| `broker/executor.py` | Enige route naar de broker: mode-check → status-check (approved) → order → fill verwerken → audit |
| `audit/log.py` + `api/routes_audit.py` | Append-only audit-trail, doorzoekbaar op type/actor/entiteit/tekst |
| `api/` | REST-endpoints voor portefeuille, voorstellen, admin-triggers, audit |
| `main.py` | App-setup; maakt tabellen en seedt instrumenten + startcash bij opstarten |

## Voorstel-lifecycle

```
pending_risk ──risk ok──▶ pending_approval ──user──▶ approved ──▶ executed | failed
     │                          │
     └──risk faalt──▶ rejected_risk (eindstatus)     └──user──▶ rejected
hold-advies ──▶ noop (niets uit te voeren)
```

Elke overgang schrijft een audit-event met actor (`llm`, `risk`, `user`, `broker`).

## Frontend (frontend/)

Vite + React + TypeScript, drie schermen: Portefeuille, Voorstellen
(approve/reject met rationale en risk-notes), Historie (audit). Praat via
`/api` met de backend (Vite-proxy in dev, nginx in Docker).

## Data & deployment

- **PostgreSQL** lokaal via docker-compose (`postgres:16`), in de cloud Azure
  Postgres Flexible Server — zelfde `DATABASE_URL`-vorm, zelfde code.
- **Docker**: `docker compose up` start db + backend (poort 8000) + frontend
  (poort 8080). Cloud: Azure Container Apps + Key Vault, zie `infra/azure/`.
- **Secrets**: nooit in code of logs; lokaal `.env` (in `.gitignore`), cloud
  Key Vault-referenties. Externe verbindingen (Anthropic, yfinance, IBKR
  Gateway-host, Azure) lopen over TLS.

## Veiligheidsprincipes

1. Het LLM adviseert alleen; de risk-engine en de gebruiker beslissen.
2. Niets wordt uitgevoerd zonder expliciete goedkeuring per voorstel; de
   risk-engine toetst bovendien opnieuw op het moment van uitvoeren, omdat de
   portefeuille sinds het genereren veranderd kan zijn.
3. Live trading vereist drie bewuste, gelijktijdige configuratiewijzigingen
   buiten de applicatie om (ADR-004); default is en blijft paper.
4. Elk voorstel, elke beslissing en elke orderpoging staat in de audit-trail.

Zie `adr/` voor de kernkeuzes en `docs/NEXT_STEPS_LIVE.md` voor het pad naar
live handelen.
