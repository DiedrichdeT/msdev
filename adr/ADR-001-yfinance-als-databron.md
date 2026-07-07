# ADR-001: yfinance als databron voor het MVP

**Status:** geaccepteerd (2026-07-07)

## Beslissing
Koersgeschiedenis, fundamentals en nieuws komen via de `yfinance`-bibliotheek
(Yahoo Finance) binnen; één ingestiemodule (`backend/app/data/ingest.py`).

## Context
Het MVP heeft per watchlist-aandeel dagkoersen, fundamentals en nieuws nodig.
Betaalde feeds (Polygon, Alpha Vantage premium, EOD Historical) kosten geld en
een extra API-key; het MVP is voor eigen gebruik met ~28 aandelen en lage
verversfrequentie.

## Gevolgen
- Geen extra API-key of kosten; dekt NL/EU (`.AS`, `.DE`, `.PA`) én VS-tickers.
- Yahoo is een onofficiële bron: velden kunnen ontbreken en rate limits zijn
  ongedocumenteerd. Daarom is de ingestie idempotent en faalt één symbool
  nooit de hele run (fouten worden per symbool geauditeerd).
- De ingestie zit achter één module; een betaalde feed later inpluggen raakt
  alleen `data/ingest.py`.
