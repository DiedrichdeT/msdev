# ADR-006: EUR als rekenvaluta; USD omgerekend met dagelijkse EURUSD-koers

**Status:** geaccepteerd (2026-07-07, n.a.v. verificatie-review)

## Beslissing
Cash, risicolimieten en portefeuillewaardering zijn in EUR. Instrumenten
noteren in hun eigen valuta (EUR of USD); USD-bedragen worden omgerekend met de
laatst bekende EURUSD-dagkoers, die de data-pipeline samen met de koersdata
ophaalt (yfinance-ticker `EURUSD=X`, tabel `fx_rates`). Ontbreekt de koers
terwijl er omgerekend moet worden, dan blokkeert het systeem hard
(`MissingFxRateError` / risk-check faalt) in plaats van stil 1:1 te rekenen.

## Context
De verificatie-review vond dat USD-orders 1:1 met EUR-cash werden verrekend,
waardoor de no-leverage-check en de positie-/sectorgewichten er structureel
naast zaten (orde van grootte: de EURUSD-koers).

## Gevolgen
- `portfolio.to_eur()` is het enige omrekenpunt; gebruikt in waardering,
  risk-toetsing en fill-verwerking.
- Posities en koersen blijven in native valuta zichtbaar (avg_cost,
  reference_price); waarde, gewichten en winst/verlies zijn EUR.
- Vereenvoudiging: de omrekening gebruikt de laatste dagkoers, geen
  intraday-FX en geen FX-resultaatattributie. Voor een MVP met dagdata is dat
  passend; de afwijking is een fractie van een procent per dag.
