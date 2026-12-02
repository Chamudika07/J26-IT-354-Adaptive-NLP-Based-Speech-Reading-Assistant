"""Development-only, synthetic-only local Ollama report transport and smoke harness.

No production imports, external projections, database, identity lookup or storage.
HTTPX is an existing development dependency. No Ollama SDK, cloud service or model
download is used. Runtime environment (never loads .env or shared app Settings):
    APP_ENV=development
    READBUDDY_SYNTHETIC_OLLAMA_ENABLED=1
    OLLAMA_REPORT_MODEL=qwen3:4b                 (default; local 4B tags only)
    OLLAMA_REPORT_BASE_URL=http://127.0.0.1:11434 (default; loopback only)
    OLLAMA_REPORT_TIMEOUT_SECONDS=30            (optional; maximum 120)

After explicit human authorization, from apps/backend:
    uv run --frozen python -m app.modules.learner_modelling.ollama_report_smoke \
        --allow-ollama-request

The CLI prints status only, never a prompt, narrative or raw model response.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os

import httpx

from app.modules.learner_modelling.ollama_transport import (
    _INSTRUCTIONS as _INSTRUCTIONS,
)
from app.modules.learner_modelling.ollama_transport import (
    _LOCAL_MODELS as _LOCAL_MODELS,
)
from app.modules.learner_modelling.ollama_transport import (
    OllamaNarrativeProvider,
    _configured_smoke_limits,
)
from app.modules.learner_modelling.ollama_transport import (
    SmokeDiagnostics as SmokeDiagnostics,
)
from app.modules.learner_modelling.ollama_transport import (
    _OllamaSmokeLimits as _OllamaSmokeLimits,
)
from app.modules.learner_modelling.report_contracts import NarrativeRequest
from app.modules.learner_modelling.report_evidence import build_structured_report
from app.modules.learner_modelling.report_narrative import (
    NarrativeUnavailable,
    ReportGenerationResult,
    generate_progress_report,
)
from app.modules.learner_modelling.report_synthetic import build_synthetic_projection


class SyntheticOllamaNarrativeProvider(OllamaNarrativeProvider):
    """The CLI remains bound to its fixed synthetic fixture; never accepts live evidence."""

    def __init__(
        self,
        *,
        authorized: bool = False,
        transport: httpx.AsyncBaseTransport | None = None,
        diagnostics: SmokeDiagnostics | None = None,
    ) -> None:
        self._authorized = authorized
        super().__init__(
            request=build_structured_report(build_synthetic_projection()).narrative_request,
            enabled=True,
            transport=transport,
            diagnostics=diagnostics,
        )

    async def generate(
        self, request: NarrativeRequest, *, timeout_seconds: float, max_output_chars: int
    ) -> str:
        if (
            self._authorized is not True
            or os.environ.get("READBUDDY_SYNTHETIC_OLLAMA_ENABLED") != "1"
        ):
            raise NarrativeUnavailable("disabled")
        return await super().generate(
            request, timeout_seconds=timeout_seconds, max_output_chars=max_output_chars
        )


async def run_synthetic_ollama_smoke_test(
    *,
    authorized: bool = False,
    _transport: httpx.AsyncBaseTransport | None = None,
    diagnostics: SmokeDiagnostics | None = None,
) -> ReportGenerationResult:
    """One local attempt; callers cannot supply learner evidence or identity."""
    projection = build_synthetic_projection()
    limits = _OllamaSmokeLimits()
    if (
        authorized is True
        and os.environ.get("READBUDDY_SYNTHETIC_OLLAMA_ENABLED") == "1"
        and os.environ.get("APP_ENV") == "development"
    ):
        try:
            limits = _configured_smoke_limits()
        except NarrativeUnavailable:
            return ReportGenerationResult(
                build_structured_report(projection), "unavailable", None, "configuration_required"
            )
    return await generate_progress_report(
        projection,
        provider=SyntheticOllamaNarrativeProvider(
            authorized=authorized, transport=_transport, diagnostics=diagnostics
        ),
        limits=limits,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Synthetic-only loopback Ollama smoke test")
    parser.add_argument(
        "--allow-ollama-request",
        action="store_true",
        help="Use only after explicit authorization for one local synthetic call",
    )
    parser.add_argument(
        "--diagnostics",
        action="store_true",
        help="Print content-free phase timings and allowlisted server counters",
    )
    args = parser.parse_args()
    diagnostic = SmokeDiagnostics() if args.diagnostics else None
    result = asyncio.run(
        run_synthetic_ollama_smoke_test(
            authorized=args.allow_ollama_request, diagnostics=diagnostic
        )
    )
    print(
        json.dumps(
            {
                "synthetic_only": True,
                "local_only": True,
                "status": result.status,
                "reason": result.unavailable_reason,
                **({"diagnostics": diagnostic.snapshot()} if diagnostic is not None else {}),
            }
        )
    )
    return 0 if result.status == "validated_narrative" else 1


if __name__ == "__main__":
    raise SystemExit(main())
