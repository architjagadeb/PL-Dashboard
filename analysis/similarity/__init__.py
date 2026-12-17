"""Phase 5.3 similarity experiments (ROADMAP 7.3).

Compares similarity configurations (feature set × normalisation × metric × weighting) within each
FPL position, on the Phase 5.2 candidate feature sets. Experimental code only: not C6, no production
configuration. A shortlist is reported only where the pre-registered rule in config.py distinguishes
configurations; otherwise the result is recorded as inconclusive. The final selection follows the
AC-122 football review (ANALYTICAL_FEASIBILITY recommendation 9.8).

Run: uv run python -m analysis.similarity
"""
