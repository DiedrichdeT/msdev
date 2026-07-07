# Trading-adviseur dashboard (frontend)

Licht React + TypeScript dashboard (Vite) voor de persoonlijke AI trading-adviseur.
De FastAPI-backend draait op `http://localhost:8000`; de Vite dev-server proxyt `/api` daarheen.

## Ontwikkelen

```bash
npm install
npm run dev
```

Open daarna http://localhost:5173. Zorg dat de backend op poort 8000 draait.

## Productie-build

```bash
npm run build
```

De build (typecheck + bundel) komt in `dist/`. Lokaal bekijken kan met `npm run preview`.

## Schermen

- **Portefeuille** — cash, totale waarde, posities (gewicht %, ongerealiseerde W/V), sectorverdeling, watchlist.
- **Voorstellen** — voorstellen met status `pending_approval` bovenaan met knoppen Goedkeuren/Afwijzen (met bevestiging); daaronder recente voorstellen met statusbadges.
- **Historie** — doorzoekbare audit-log met event-type-filter en vrije zoektekst.

De header toont de trading-mode en broker-backend uit `/api/admin/status`, plus knoppen om de
data-pipeline en de analyse te starten (kunnen 1–10 minuten duren; knoppen zijn tijdens een run uitgeschakeld).
