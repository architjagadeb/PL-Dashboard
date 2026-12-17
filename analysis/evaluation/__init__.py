"""Phase 5.4 model evaluation machinery (ROADMAP 7.4): AC-122 expert review.

Experimental analysis code only: not C5/C6, no production configuration, and no configuration is
selected here. Workflow (each step needs separate approval before it is run on real data):
  freeze      read the current dataset once into hashed, git-ignored frozen inputs (frozen.py);
  queries     seeded, stratified query selection with familiarity screening (queries.py);
  nominations independent expert nominations, validated and locked BEFORE any model output (forms.py);
  packet      blinded rating packet, generated only from locked nominations; no key file is written;
  ratings     validated and locked;
  unblind     lists rebuilt deterministically from the frozen inputs; packet hash must match;
  analysis    pre-registered scores and tests (analysis.py, stats.py).
Everything containing names or player keys belongs under data/analysis/ (git-ignored, BR-11).
"""
