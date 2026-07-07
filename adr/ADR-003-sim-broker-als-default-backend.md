# ADR-003: Sim-broker als default, IBKR paper via config

**Status:** geaccepteerd (2026-07-07)

## Beslissing
Twee broker-backends achter één interface (`broker/base.py`): `sim` (fill op
laatste slotkoers uit de eigen database) en `ibkr` (ib_async naar IB Gateway/TWS
in paper-modus). Default is `sim`; wisselen is één env-variabele
(`BROKER_BACKEND=ibkr`).

## Context
IBKR vereist een draaiende Gateway/TWS met ingelogd paper-account. Dat is er
niet in CI, niet in de cloud-sandbox en vaak ook lokaal niet. Zonder fallback
zou de hele goedkeur-flow onbruikbaar en ontestbaar zijn.

## Gevolgen
- `docker compose up` levert direct een werkend systeem inclusief uitvoering,
  zonder IBKR-account.
- De goedkeur- en uitvoeringsflow is end-to-end getest tegen de sim-backend
  (`tests/test_api_flow.py`).
- Orders registreren altijd welke backend en modus is gebruikt
  (`orders.broker_backend`, `orders.trading_mode`).
- De IBKR-integratie is pas echt geverifieerd zodra er een paper-account
  gekoppeld is (zie docs/NEXT_STEPS_LIVE.md, stap 1).
