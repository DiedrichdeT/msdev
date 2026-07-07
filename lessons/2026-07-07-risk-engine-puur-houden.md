# Houd de risk-engine een pure functie over expliciete input; geen database of config erin.

`risk/engine.py` kent geen SQLAlchemy, geen settings-object en geen LLM: het
ontvangt actie, aantal, prijs, sector, een `PortfolioState`-snapshot en de
limieten, en geeft een `RiskResult` met alle checks (ook de geslaagde) terug.

Waarom het ertoe doet: hierdoor was de engine in één sessie volledig te
unit-testen (15 gevallen, incl. randgevallen als bestaande positie meetellen en
sector-onbekend) zonder database, en is de uitleg per check letterlijk
herbruikbaar als `risk_notes` in het dashboard en de audit-trail. De vertaling
van database naar `PortfolioState` zit apart in `portfolio.py`.
