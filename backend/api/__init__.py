"""C8 application services and HTTP API (FastAPI; ADR-0003). Local machine only (BR-11, API_DESIGN 10).

FastAPI is used only inside this package (TECH_STACK_DECISIONS T-4 boundary). The API is read-only.

Run: uv run python -m backend.api   (binds to 127.0.0.1 only)
"""
