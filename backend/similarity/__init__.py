"""Similar Player Search: a ranked, explained list of statistically similar players (M1, step 1).

EXPERIMENTAL. The configuration is a provisional default (MODEL_DECISION v0.1, option B), not an
approved methodology (FR-23). Every result carries that label.

Reuses the analysis code rather than copying it: the read-only snapshot and per-90 frames
(analysis.eda), and normalisation, weights, neighbour ranking and contribution terms
(analysis.similarity.engine). Local use only (BR-11).

Run: uv run python -m backend.similarity "<player name or id>"
"""
