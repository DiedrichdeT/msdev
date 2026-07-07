# Gebruik `client.messages.parse()` met een Pydantic-schema voor LLM-voorstellen; parse nooit zelf JSON uit vrije tekst.

De analyse-engine gebruikt `anthropic` SDK `messages.parse(output_format=ProposalOutput)`
(geverifieerd tegen SDK 0.116.0). De API dwingt het schema af en de SDK levert
een gevalideerd Pydantic-object terug (`response.parsed_output`).

Waarom het ertoe doet: eerdere aanpakken (JSON uit een tekstblok knippen, of
"antwoord alleen met JSON"-prompts) breken op markdown-fences, afgekapte output
en ontbrekende velden — precies het soort stille fouten dat je niet wilt in een
keten die richting een broker gaat. Assistant-prefill is bovendien verwijderd
op de huidige modellen; structured outputs is de bedoelde vervanging.
