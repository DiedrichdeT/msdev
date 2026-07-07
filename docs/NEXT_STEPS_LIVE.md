# Checklist: volgende stappen richting live handelen

Werk deze lijst in volgorde af. Ga pas naar een volgende stap als de vorige
minimaal enkele weken probleemloos heeft gedraaid.

## 1. IBKR paper-account koppelen (eerste echte broker-test)
- [ ] IBKR-account met paper-trading aanmaken; IB Gateway (of TWS) installeren
      en inloggen op het paper-account (Gateway paper luistert op poort 4002).
- [ ] In `.env`: `BROKER_BACKEND=ibkr`, `IBKR_HOST=127.0.0.1`, `IBKR_PORT=4002`.
      `TRADING_MODE` blijft `paper`.
- [ ] Eén klein voorstel goedkeuren en controleren: order zichtbaar in de
      IBKR paper-omgeving, fill-prijs en positie kloppen in het dashboard,
      audit-log compleet.
- [ ] Contract-mapping controleren voor alle EU-tickers op de watchlist
      (`broker/ibkr.py`: AEB/IBIS/SBF) — plaats per beurs één testorder.

## 2. Enkele weken paper draaien en beoordelen
- [ ] Pipeline en analyse op een vast ritme draaien (bijv. wekelijks) en elk
      voorstel bewust goed- of afkeuren.
- [ ] Achteraf toetsen: waren de rationales kloppend? Hoe verhoudt het
      resultaat zich tot simpelweg niets doen / een indexfonds?
- [ ] Risk-limieten evalueren (nu 12% per positie, 30% per sector) en bewust
      herbevestigen of aanpassen — elke wijziging expliciet vastleggen.

## 3. Operationele hardening
- [ ] Alembic toevoegen zodra een schemawijziging nodig is (zie ADR-005).
- [ ] Back-ups van de Postgres-database (lokaal dump-script of Azure automated
      backups) en een restore-test.
- [ ] Monitoring/alerts op mislukte pipeline-runs en order-fouten (audit-log
      bevat alles al; een simpele dagelijkse check volstaat om te beginnen).
- [ ] Dashboard afschermen zodra het buiten localhost draait (in Azure:
      Container Apps-authenticatie of IP-restrictie — het MVP heeft bewust
      geen eigen auth).

## 4. Pas dan: live overwegen
- [ ] Klein startbedrag bepalen dat je volledig kunt missen; risicolimieten
      daarop herijken.
- [ ] Live activeren vereist bewust, buiten de app om, alle drie de sloten
      (zie `backend/app/broker/safety.py` en ADR-004):
      `TRADING_MODE=live` + exacte `LIVE_TRADING_ACK`-frase + live-poort
      (4001/7496) op de IBKR-backend.
- [ ] Eerst één minimale live-order ter verificatie; daarna geleidelijk.
- [ ] Fiscale administratie regelen (de audit-trail plus IBKR-rapportages zijn
      de bron).

Harde regel blijft ook live gelden: geen order zonder expliciete goedkeuring
per voorstel in het dashboard.
