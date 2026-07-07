# Yahoo Finance is niet bereikbaar vanuit de Claude-sandbox; test de pipeline lokaal.

De uitgaande proxy van de ontwikkelsandbox staat alleen allowlisted hosts toe;
`query1/query2.finance.yahoo.com` geeft 403 op de CONNECT. De data-pipeline kon
daarom in de bouwsessie niet live worden getest — wel is geverifieerd dat een
falend symbool de run niet breekt en netjes in `errors` + audit-log belandt.

Waarom het ertoe doet: een "pipeline werkt"-claim uit de sandbox zou vals zijn.
Eerste echte verificatie hoort lokaal te gebeuren:
`docker compose up` en dan `curl -X POST localhost:8000/api/admin/pipeline/run`.
