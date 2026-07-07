# ADR-005: PostgreSQL lokaal én cloud; SQLite alleen voor tests

**Status:** geaccepteerd (2026-07-07)

## Beslissing
Eén database-engine in alle echte omgevingen: PostgreSQL (lokaal `postgres:16`
in docker-compose, cloud Azure Postgres Flexible Server). Schemabeheer via
`Base.metadata.create_all` bij het opstarten — geen migratietool in het MVP.
Integratietests draaien op SQLite via dezelfde `DATABASE_URL`-configuratie.

## Context
De spec vraagt Postgres voor consistentie tussen lokaal en cloud. Voor tests en
sandbox-omgevingen zonder draaiende Postgres is een file-based database nodig;
SQLAlchemy maakt dat een pure configuratiekwestie.

## Gevolgen
- Lokaal en cloud gedragen zich identiek; alleen de connection string verschilt.
- Geen Alembic in het MVP: het schema is additief en `create_all` is idempotent.
  Zodra er destructieve schemawijzigingen nodig zijn, is Alembic de eerste
  toevoeging.
- Tests zijn snel en zonder externe afhankelijkheden te draaien
  (`pytest backend/tests`).
