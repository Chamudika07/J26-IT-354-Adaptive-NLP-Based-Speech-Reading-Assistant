"""Opt-in development demonstration of a public, immutable fictional fixture.

No principal, learner identifier, database session or caller evidence is accepted.
This is not a learner-resource endpoint and never substitutes for the live route.
"""

import asyncio
import os
from datetime import UTC, datetime
from urllib.parse import urlsplit

from fastapi import Request, Response

from app.core.exceptions import SecurityError
from app.modules.learner_modelling.report_evidence import build_structured_report
from app.modules.learner_modelling.report_narrative import (
    NarrativeProvider,
    NarrativeUnavailable,
    ReportGenerationLimits,
    generate_progress_report,
)
from app.modules.learner_modelling.report_synthetic import build_synthetic_projection
from app.modules.learner_modelling.synthetic_report_display import (
    LocalReportSnapshot,
    build_display_snapshot,
)

_generation = asyncio.Lock()


def configured_provider() -> NarrativeProvider:
    try:
        from app.modules.learner_modelling.ollama_transport import OllamaNarrativeProvider
    except ImportError:
        raise SecurityError(
            503, "synthetic_ai_unavailable", "Synthetic AI is unavailable"
        ) from None
    request = build_structured_report(build_synthetic_projection()).narrative_request
    return OllamaNarrativeProvider(request=request, enabled=True)


def configured_limits() -> ReportGenerationLimits:
    from app.modules.learner_modelling.ollama_transport import _configured_smoke_limits

    return _configured_smoke_limits()


def browser_origin(request: Request, response: Response) -> None:
    origin = request.headers.get("origin")
    if not origin or origin == str(request.base_url).rstrip("/"):
        return
    allowed = os.environ.get("READBUDDY_SYNTHETIC_AI_WEB_ORIGIN", "")
    try:
        parts = urlsplit(allowed)
    except ValueError:
        raise SecurityError(
            403, "synthetic_origin_forbidden", "Browser origin is not enabled"
        ) from None
    if (
        origin != allowed
        or parts.scheme not in {"http", "https"}
        or not parts.hostname
        or parts.username
        or parts.password
        or parts.path
        or parts.query
        or parts.fragment
    ):
        raise SecurityError(403, "synthetic_origin_forbidden", "Browser origin is not enabled")
    # Only this fixed public fixture supports this explicit development browser origin.
    # No credentials, wildcard origin, protected-route CORS or shared middleware changes.
    response.headers["Access-Control-Allow-Origin"] = origin
    response.headers["Vary"] = "Origin"


async def generate_synthetic_report(request: Request, response: Response) -> LocalReportSnapshot:
    response.headers["Cache-Control"] = "no-store"
    if (
        request.app.state.settings.app_env != "development"
        or os.environ.get("APP_ENV") != "development"
        or os.environ.get("READBUDDY_SYNTHETIC_AI_REPORTS_ENABLED") != "1"
    ):
        raise SecurityError(404, "not_found", "Not found")
    browser_origin(request, response)
    # Even learner IDs in query/body are forbidden: the resource is a fixed fixture.
    if request.query_params:
        raise SecurityError(422, "invalid_request", "This demonstration accepts no input")
    async for chunk in request.stream():
        if chunk:
            raise SecurityError(422, "invalid_request", "This demonstration accepts no input")
    if _generation.locked():
        raise SecurityError(429, "synthetic_ai_busy", "Synthetic generation is already running")
    async with _generation:
        try:
            model = os.environ.get("OLLAMA_REPORT_MODEL", "qwen3:4b")
            result = await generate_progress_report(
                build_synthetic_projection(),
                provider=configured_provider(),
                limits=configured_limits(),
            )
            return build_display_snapshot(result, model=model, generated_at=datetime.now(UTC))
        except (NarrativeUnavailable, ValueError):
            raise SecurityError(
                503, "synthetic_ai_unavailable", "Synthetic AI is unavailable"
            ) from None
