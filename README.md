# AI Trading Advisor (persoonlijk, paper-trading)

Persoonlijke AI trading-adviseur: yfinance-data → Claude-analyse per aandeel →
deterministische risk-guardrails → menselijke goedkeuring in een webdashboard →
uitvoering in paper-trading (sim of IBKR paper). Zie `ARCHITECTURE.md`.

## Lokaal starten

```bash
cp .env.example .env        # vul minimaal ANTHROPIC_API_KEY in
docker compose up --build
```

- Dashboard: http://localhost:8080
- API: http://localhost:8000 (docs op /docs)

Eerste gebruik: klik in het dashboard op "Data verversen" (haalt koersen,
fundamentals en nieuws op; enkele minuten) en daarna "Analyse draaien". Nieuwe
voorstellen verschijnen onder "Voorstellen"; niets wordt uitgevoerd zonder jouw
goedkeuring per voorstel.

## Zonder Docker (ontwikkeling)

```bash
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
DATABASE_URL=sqlite:///dev.db .venv/bin/uvicorn app.main:app --reload   # backend op :8000
cd frontend && npm install && npm run dev                               # dashboard op :5173
```

## Tests

```bash
cd backend && .venv/bin/python -m pytest tests/
```

## Veiligheid

- Default is paper-trading met een gesimuleerde broker; IBKR paper via
  `BROKER_BACKEND=ibkr` (Gateway op poort 4002).
- Live trading staat achter een drievoudig slot en kan niet per ongeluk aan
  (`backend/app/broker/safety.py`, ADR-004).
- Secrets alleen via `.env` (niet committen) of Azure Key Vault.

## Documentatie

- `ARCHITECTURE.md` — opbouw en dataflow
- `adr/` — kernbeslissingen (ADR-001 t/m ADR-005)
- `lessons/` — sessienotities: één les per bestand
- `docs/NEXT_STEPS_LIVE.md` — checklist richting live handelen
- `infra/azure/` — Azure Container Apps + Key Vault + Postgres Flexible Server
