# ADR-002: LLM adviseert, deterministische risk-engine beslist

**Status:** geaccepteerd (2026-07-07)

## Beslissing
De Anthropic API (Claude, default `claude-opus-4-8`, configureerbaar) genereert
voorstellen als gestructureerde output (`messages.parse` met een
Pydantic-schema). Elk voorstel gaat daarna door `risk/engine.py`: pure functies
zonder LLM-invloed. Een voorstel dat een check faalt krijgt status
`rejected_risk` en kan nooit worden goedgekeurd of uitgevoerd.

## Context
LLM-output is niet deterministisch en kan (ondanks instructies) limieten
overschrijden. De spec eist harde limieten die het LLM niet kan overschrijven.

## Gevolgen
- De risk-limieten staan in config (max positie 12%, max sector 30% als
  gebalanceerde defaults binnen de gevraagde 10-15%-band); leverage- en
  short-verboden zijn bewust níét configureerbaar.
- Het LLM krijgt de limieten wel in zijn prompt (minder afgekeurde voorstellen),
  maar de engine is de enige autoriteit.
- De risk-engine is puur en volledig unit-getest (`tests/test_risk_engine.py`).
