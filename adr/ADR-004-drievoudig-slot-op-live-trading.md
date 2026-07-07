# ADR-004: Drievoudig slot op live trading

**Status:** geaccepteerd (2026-07-07)

## Beslissing
Live handelen kan alleen als drie onafhankelijke voorwaarden tegelijk kloppen
(`broker/safety.py`, aangeroepen aan het begin van élke orderroute):

1. `TRADING_MODE=live` (default is `paper`);
2. `LIVE_TRADING_ACK` bevat exact de ack-frase uit `safety.py`;
3. de IBKR-poort past bij de modus: paper weigert live-poorten (7496/4001),
   live weigert paper-poorten (7497/4002), en live kan alleen via de
   IBKR-backend.

Een half-omgezette configuratie (bijv. wel mode, geen frase; of live-mode op een
paper-poort) blokkeert álle orders in plaats van stilletjes door te gaan.

## Context
De spec eist dat live trading nooit per ongeluk aan kan staan en alleen via een
bewuste, aparte configuratiewijziging buiten de sessie om wordt geactiveerd.
Eén enkele boolean is daarvoor te fragiel (typo, verkeerd .env-bestand,
copy-paste).

Als vierde slot (defense-in-depth, n.a.v. de verificatie-review) controleert
`broker/ibkr.py` ná het verbinden ook het accounttype: in paper-modus worden
orders geweigerd als een van de accounts bij de Gateway geen paper-account is
(IBKR paper-accounts beginnen met 'D'). Een live Gateway op een onverwachte
poort komt daar niet doorheen.

## Gevolgen
- Paper is de default zonder enige configuratie.
- De poortcheck vangt ook het geval waarin iemand per ongeluk een live Gateway
  aan een paper-configuratie koppelt.
- Alle combinaties zijn getest in `tests/test_broker_safety.py`.
- In de Azure-configuratie staat `TRADING_MODE=paper` hard in de app-config;
  live vereist dus een bewuste infra-wijziging plus de ack-frase in Key Vault.
