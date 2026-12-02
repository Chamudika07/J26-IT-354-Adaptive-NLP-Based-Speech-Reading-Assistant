"""Validated fixed-fixture display projection shared by development export paths."""

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.modules.learner_modelling.report_evidence import build_structured_report
from app.modules.learner_modelling.report_narrative import (
    NarrativeUnavailable,
    ReportGenerationResult,
    validate_narrative,
)
from app.modules.learner_modelling.report_synthetic import build_synthetic_projection

_LOCAL_MODELS = frozenset({"qwen3:4b", "qwen3:4b-q4_K_M", "qwen3:4b-q8_0", "qwen3:4b-fp16"})


class LocalReportSnapshot(BaseModel):
    """Only approved display text; no identities, prompts, references or fingerprints."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    schemaVersion: Literal["synthetic-local-report-v1"] = "synthetic-local-report-v1"
    synthetic: Literal[True] = True
    source: Literal["local-ollama"] = "local-ollama"
    validated: Literal[True] = True
    role: Literal["learner"] = "learner"
    model: str
    generatedAt: str
    reportingStartUtc: str
    reportingEndUtc: str
    statements: tuple[str, ...]


def build_display_snapshot(
    result: ReportGenerationResult, *, model: str, generated_at: datetime
) -> LocalReportSnapshot:
    """Revalidate against our own fixed learner fixture, never a caller's evidence."""
    expected = build_structured_report(build_synthetic_projection())
    if (
        result.status != "validated_narrative"
        or result.unavailable_reason is not None
        or result.narrative is None
        or result.factual_report != expected
        or model not in _LOCAL_MODELS
        or generated_at.tzinfo is None
        or generated_at.utcoffset() is None
    ):
        raise NarrativeUnavailable("invalid_narrative")
    draft = validate_narrative(expected.narrative_request, result.narrative.model_dump_json())
    period = expected.projection.reporting_period
    return LocalReportSnapshot(
        model=model,
        generatedAt=generated_at.astimezone(UTC).isoformat(timespec="seconds"),
        reportingStartUtc=period.start_at_utc.isoformat(),
        reportingEndUtc=period.end_at_utc.isoformat(),
        statements=tuple(item.text for item in draft.statements),
    )
