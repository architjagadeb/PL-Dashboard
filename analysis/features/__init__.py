"""Phase 5.2 feature engineering evidence (ROADMAP 7.2).

Evaluates, by position and at two descriptive minutes levels (450+, 900+), which statistics are
suitable comparison features, whether per-90 is justified, how normalisation methods behave,
how missing and low-minute values behave, and where features are redundant.

It proposes CANDIDATE feature sets and one proposed baseline, carried into Phase 5.3. It does not
fix a feature set, weights, a normalisation, a minimum-minutes rule (FR-28), shrinkage or a
similarity configuration (ANALYTICAL_FEASIBILITY section 8 decisions stay open).

Run: uv run python -m analysis.features
"""
