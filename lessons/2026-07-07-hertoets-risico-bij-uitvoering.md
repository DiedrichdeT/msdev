# Toets risicolimieten opnieuw op het moment van uitvoeren, niet alleen bij genereren; een goedkeuring kan verouderd zijn.

Gevonden door de onafhankelijke verificatie-subagent: de risk-check draaide
alleen bij het genereren van een voorstel. Tussen genereren en goedkeuren kan
de portefeuille veranderen (ander voorstel uitgevoerd, koersen ververst), dus
twee elk-op-zich-geldige koopvoorstellen konden samen tot negatieve cash
(feitelijk leverage) leiden, en twee verkoopvoorstellen tot een shortpositie.

Fix (drie lagen): (1) `broker/executor.py` draait `evaluate_proposal` opnieuw
tegen de verse portefeuillestand en actuele koers vlak vóór de broker-call en
zet het voorstel anders alsnog op `rejected_risk`; (2) `apply_fill` heeft harde
invarianten (cash ≥ 0, verkoop ≤ positie) die raisen in plaats van stil fout te
administreren; (3) de approve-route claimt het voorstel met een atomaire
conditionele UPDATE zodat dubbelklikken/gelijktijdige requests maar één order
kunnen opleveren. Gedekt door `tests/test_api_flow.py`
(`test_stale_approval_is_rechecked_at_execution`, `test_stale_sell_cannot_go_short`).

Waarom het ertoe doet: "de risk-engine is bindend" is alleen waar als hij op
het laatste beslismoment draait — check-then-act zonder her-check is precies
waar hard-lijkende garanties stilletjes breken.
