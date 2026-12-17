"""Diagnostics recorded with an ingestion run (ER E20, RELATIONAL_SCHEMA 5.2)."""

from __future__ import annotations

from dataclasses import dataclass

WARNING, ERROR, FAILURE = "warning", "error", "failure"


@dataclass(frozen=True)
class Diagnostic:
    severity: str  # warning: recorded only; error: item-level, rejects; failure: run-level reason
    kind: str      # one of run_diagnostic.kind
    message: str
    provider_reference: str | None = None
    statistic_code: str | None = None
    expected_value: float | None = None
    observed_value: float | None = None
    season_id: str | None = None

    @property
    def difference(self) -> float | None:
        if self.expected_value is None or self.observed_value is None:
            return None
        return self.observed_value - self.expected_value


class RunRejected(Exception):
    """A gate or check rejected the run. ``diagnostics`` holds every finding so far."""

    def __init__(self, diagnostics: list[Diagnostic]):
        failures = [d for d in diagnostics if d.severity == FAILURE]
        assert failures, "a rejected run needs at least one failure diagnostic (C-13)"
        super().__init__(failures[0].message)
        self.diagnostics = diagnostics

    @property
    def category(self) -> str:
        """failure_category: the first failure recorded (ER assumption 9)."""
        return next(d.kind for d in self.diagnostics if d.severity == FAILURE)


def failure(kind: str, message: str, **extra) -> Diagnostic:
    return Diagnostic(FAILURE, kind, message, **extra)


def reject_if_errors(diagnostics: list[Diagnostic], summary: str) -> None:
    """Item-level errors reject the run; add the run-level failure named after the first error."""
    errors = [d for d in diagnostics if d.severity == ERROR]
    if errors:
        kinds = sorted({d.kind for d in errors})
        diagnostics.append(failure(errors[0].kind, f"{summary}: {len(errors)} error(s) ({', '.join(kinds)})"))
        raise RunRejected(diagnostics)
