"""Consent-protected learner reports; no synthetic fallback and no report persistence."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, ConfigDict

from app.core.exceptions import SecurityError
from app.modules.learner_modelling.dashboard_projections import LearnerProgressProjection
from app.modules.learner_modelling.report_contracts import (
    NarrativeDraft,
    NarrativeRequest,
    ReportContract,
)
from app.modules.learner_modelling.report_evidence import build_structured_report
from app.modules.learner_modelling.report_narrative import (
    NarrativeProvider,
    ReportGenerationLimits,
    generate_progress_report,
)


class GeneratedLearnerReport(ReportContract):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    schema_version: Literal["learner-ai-report-v1"] = "learner-ai-report-v1"
    learner_id: UUID
    status: Literal["validated_narrative"] = "validated_narrative"
    provider: Literal["local-ollama"] = "local-ollama"
    model: str
    generated_at: AwareDatetime
    evidence: LearnerProgressProjection
    approved_request: NarrativeRequest
    narrative: NarrativeDraft


def configured_provider(request: NarrativeRequest) -> NarrativeProvider:
    if (
        os.environ.get("APP_ENV") != "development"
        or os.environ.get("READBUDDY_LOCAL_REPORTS_ENABLED") != "1"
    ):
        raise SecurityError(503, "ai_report_unavailable", "AI report generation is unavailable")
    try:
        # HTTPX is an existing development dependency. Release imports do not require it.
        from app.modules.learner_modelling.ollama_transport import OllamaNarrativeProvider
    except ImportError:
        raise SecurityError(
            503, "ai_report_unavailable", "AI report generation is unavailable"
        ) from None
    return OllamaNarrativeProvider(request=request, enabled=True)


async def generate_authorized_report(
    learner_id: UUID, evidence: LearnerProgressProjection
) -> GeneratedLearnerReport:
    model = os.environ.get("OLLAMA_REPORT_MODEL", "qwen3:4b")
    prepared = build_structured_report(evidence)
    provider = configured_provider(prepared.narrative_request)
    # Same bounded transport and factual validator as the offline CLI. No free-form fallback.
    result = await generate_progress_report(
        evidence, provider=provider, limits=ReportGenerationLimits(timeout_seconds=30)
    )
    if result.status != "validated_narrative" or result.narrative is None:
        raise SecurityError(503, "ai_report_unavailable", "AI report generation is unavailable")
    return GeneratedLearnerReport(
        learner_id=learner_id,
        model=model,
        generated_at=datetime.now(UTC),
        evidence=evidence,
        approved_request=prepared.narrative_request,
        narrative=result.narrative,
    )
