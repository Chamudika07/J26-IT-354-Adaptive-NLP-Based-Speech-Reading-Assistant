"""HTTP contract tests with real C4 services and synthetic repository/auth boundaries.

No database fixtures, network providers or production consent decisions are used.
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import authentication_required
from app.db.session import get_session
from app.modules.auth import dependencies
from app.modules.auth.contracts import Principal
from app.modules.learner_modelling import repository, service
from app.modules.learner_modelling.historical import (
    HistoricalDataIntegrityError,
    HistoricalResultLimitExceeded,
    HistoricalSessionRecord,
)
from app.modules.learner_modelling.router import get_learning_support_consent_checker
from app.modules.learner_modelling.schemas import ReadingSessionIngest
from app.modules.learners import repository as learner_repository

ROOT = "/api/v1/learner-modelling"
FINALIZED_SESSION = Path(__file__).parents[1] / "fixtures/component4/finalized_session_v1.json"
NOW = datetime(2026, 1, 5, tzinfo=UTC)
PARAMS = {"start_at_utc": "2026-01-01T00:00:00Z", "end_at_utc": "2026-02-01T00:00:00Z"}
PATHS = [
    ("learner", "progress"),
    ("guardian", "guardian-summary"),
    ("educator", "educator-analytics"),
]


@pytest.fixture
def boundary(application, monkeypatch):
    db = MagicMock(spec=Session)
    actor_id, learner_id = uuid4(), uuid4()
    principal = Principal(
        actor_id,
        "synthetic-http",
        frozenset({"learner"}),
        uuid4(),
        NOW,
        uuid4(),
        NOW,
        NOW + timedelta(hours=1),
    )
    profile = SimpleNamespace(learner_user_id=actor_id)
    monkeypatch.setattr(learner_repository, "accessible_profile", lambda *_args, **_kw: profile)
    guardian = MagicMock(return_value=None)
    educator = MagicMock(return_value=None)
    monkeypatch.setattr(learner_repository, "guardian_level", guardian)
    monkeypatch.setattr(learner_repository, "educator_level", educator)
    monkeypatch.setattr(learner_repository, "current_time", lambda *_: NOW)
    history = MagicMock(
        return_value=(
            HistoricalSessionRecord(
                id=uuid4(),
                session_start_time=NOW,
                task_type="independent_reading",
                difficulty_tier="intermediate",
                support_mode="adaptive",
                completion_status="completed",
                words_attempted=100,
                words_correct=90,
                target_word_count=100,
                active_duration_ms=60000,
                total_duration_ms=70000,
                hesitation_count=2,
                total_pause_duration_ms=None,
            ),
        )
    )
    monkeypatch.setattr(repository, "get_bounded_learner_session_history", history)
    application.dependency_overrides[get_session] = lambda: db
    state = SimpleNamespace(
        db=db,
        principal=principal,
        learner_id=learner_id,
        history=history,
        guardian=guardian,
        educator=educator,
        profile=profile,
        app=application,
    )
    with TestClient(application) as client:
        state.client = client
        yield state
    application.dependency_overrides.clear()


def allow_test_identity(boundary, role="learner", *, consent=True):
    from dataclasses import replace

    boundary.principal = replace(boundary.principal, roles=frozenset({role}))
    boundary.app.dependency_overrides[dependencies.get_current_principal] = lambda: (
        boundary.principal
    )
    if role == "guardian":
        boundary.guardian.return_value = "viewer"
    if role == "educator":
        boundary.educator.return_value = "viewer"
    if consent:
        boundary.app.dependency_overrides[get_learning_support_consent_checker] = lambda: (
            lambda *_: None
        )


def payload(boundary):
    session = ReadingSessionIngest.model_validate_json(FINALIZED_SESSION.read_bytes())
    return session.model_dump(mode="json", exclude_unset=True) | {
        "learner_id": str(boundary.learner_id)
    }


@pytest.mark.parametrize("role,suffix", PATHS)
def test_real_reporting_pipeline_returns_only_role_projection(boundary, role, suffix):
    allow_test_identity(boundary, role)
    response = boundary.client.get(f"{ROOT}/learners/{boundary.learner_id}/{suffix}", params=PARAMS)
    assert response.status_code == 200
    data = response.json()
    assert data["included_session_count"] == 1
    assert data["reporting_period"]["start_at_utc"] == "2026-01-01T00:00:00Z"
    assert response.headers["cache-control"] == "no-store"
    assert not {"learner_id", "request_digest", "engagement_score", "recommendation"} & data.keys()
    if role == "educator":
        assert "partitions" in data and "contexts" not in data
    else:
        assert "contexts" in data and "partitions" not in data
    query = boundary.history.call_args.args[1]
    assert query.learner_id == boundary.learner_id
    boundary.db.commit.assert_not_called()


@pytest.mark.parametrize("role,suffix", PATHS)
def test_default_missing_consent_denies_before_history(boundary, role, suffix):
    allow_test_identity(boundary, role, consent=False)
    response = boundary.client.get(f"{ROOT}/learners/{boundary.learner_id}/{suffix}", params=PARAMS)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "consent_required"
    boundary.history.assert_not_called()


@pytest.mark.parametrize("role,suffix", PATHS)
def test_wrong_learner_or_missing_relationship_fails_closed(boundary, role, suffix):
    allow_test_identity(boundary, role)
    boundary.profile.learner_user_id = uuid4()
    boundary.guardian.return_value = None
    boundary.educator.return_value = None
    response = boundary.client.get(f"{ROOT}/learners/{uuid4()}/{suffix}", params=PARAMS)
    assert response.status_code == 404
    boundary.history.assert_not_called()


@pytest.mark.parametrize("role,suffix", PATHS)
def test_learner_cannot_choose_another_projection(boundary, role, suffix):
    if role == "learner":
        allow_test_identity(boundary, "educator")
    else:
        allow_test_identity(boundary)
    response = boundary.client.get(f"{ROOT}/learners/{boundary.learner_id}/{suffix}", params=PARAMS)
    assert response.status_code == 404
    boundary.history.assert_not_called()


@pytest.mark.parametrize("suffix", [p[1] for p in PATHS] + ["ingest"])
def test_missing_bearer_is_401(boundary, suffix):
    if suffix == "ingest":
        response = boundary.client.post(f"{ROOT}/reading-sessions", json=payload(boundary))
    else:
        response = boundary.client.get(
            f"{ROOT}/learners/{boundary.learner_id}/{suffix}", params=PARAMS
        )
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    boundary.history.assert_not_called()
    boundary.db.commit.assert_not_called()


def test_invalid_bearer_is_401(boundary, monkeypatch):
    def denied(*_args):
        raise authentication_required()

    monkeypatch.setattr(dependencies, "resolve_principal", denied)
    response = boundary.client.get(
        f"{ROOT}/learners/{boundary.learner_id}/progress",
        params=PARAMS,
        headers={"Authorization": "Bearer invalid"},
    )
    assert response.status_code == 401


@pytest.mark.parametrize(
    "changes",
    [
        {"start_at_utc": "2026-01-01"},
        {"end_at_utc": "2025-12-31T00:00:00Z"},
        {"end_at_utc": "2027-01-01T00:00:00Z"},
        {"session_limit": 1001},
    ],
)
def test_invalid_reporting_bounds_are_sanitized(boundary, changes):
    allow_test_identity(boundary)
    response = boundary.client.get(
        f"{ROOT}/learners/{boundary.learner_id}/progress", params=PARAMS | changes
    )
    assert response.status_code == 422
    assert response.json()["error"]["message"] == "Invalid request"
    boundary.history.assert_not_called()


@pytest.mark.parametrize(
    "error",
    [
        HistoricalDataIntegrityError("private"),
        HistoricalResultLimitExceeded("private"),
        SQLAlchemyError("private"),
    ],
)
def test_history_errors_are_sanitized(boundary, error):
    allow_test_identity(boundary)
    boundary.history.side_effect = error
    response = boundary.client.get(f"{ROOT}/learners/{boundary.learner_id}/progress", params=PARAMS)
    assert response.status_code == 503
    assert "private" not in response.text


def prepare_ingestion(boundary, monkeypatch, *, consent=True):
    allow_test_identity(boundary, consent=consent)
    monkeypatch.setattr(service, "protect_principal_for_write", lambda _db, p: p)
    monkeypatch.setattr(service, "assert_protected_session_live", lambda *_: None)
    boundary.insert_session = MagicMock(side_effect=lambda _db, row: setattr(row, "id", uuid4()))
    monkeypatch.setattr(repository, "insert_reading_session", boundary.insert_session)
    lookup = MagicMock(return_value=None)
    monkeypatch.setattr(repository, "get_session_by_client_id", lookup)
    return lookup


def test_ingest_and_exact_retry_return_minimal_receipts(boundary, monkeypatch):
    lookup = prepare_ingestion(boundary, monkeypatch)
    data = payload(boundary)
    response = boundary.client.post(f"{ROOT}/reading-sessions", json=data)
    assert response.status_code == 201
    assert set(response.json()) == {"id", "client_session_id", "created"}
    assert response.json()["created"] is True
    boundary.db.commit.assert_called_once()
    row = boundary.insert_session.call_args.args[1]
    assert response.json()["id"] == str(row.id)
    assert response.json()["client_session_id"] == data["client_session_id"]
    assert row.calculated_accuracy == Decimal("0.9000")
    assert row.calculated_wpm == Decimal("25.00")
    assert row.hesitation_count is None
    assert row.calculated_hesitation_rate is None
    assert row.pause_count is None
    assert row.total_pause_duration_ms is None
    assert row.replay_count == 0
    lookup.return_value = row
    retry = boundary.client.post(f"{ROOT}/reading-sessions", json=data)
    assert retry.status_code == 200
    assert retry.json() == response.json() | {"created": False}
    conflict = boundary.client.post(f"{ROOT}/reading-sessions", json=data | {"words_correct": 89})
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "digest_conflict"
    boundary.insert_session.assert_called_once()
    assert boundary.db.commit.call_count == 2


def test_finalized_session_appears_once_in_progress_after_exact_retry(boundary, monkeypatch):
    lookup = prepare_ingestion(boundary, monkeypatch, consent=True)
    data = payload(boundary)
    progress_url = f"{ROOT}/learners/{boundary.learner_id}/progress"

    def read_history(_db, query):
        # Expose each captured write so a second insert would appear in progress.
        stored_rows = [call.args[1] for call in boundary.insert_session.call_args_list]
        return tuple(
            HistoricalSessionRecord(
                id=row.id,
                session_start_time=row.session_start_time,
                task_type=row.task_type,
                difficulty_tier=row.difficulty_tier,
                support_mode=row.support_mode,
                completion_status=row.completion_status,
                words_attempted=row.words_attempted,
                words_correct=row.words_correct,
                target_word_count=row.target_word_count,
                active_duration_ms=row.active_duration_ms,
                total_duration_ms=row.total_duration_ms,
                hesitation_count=row.hesitation_count,
                total_pause_duration_ms=row.total_pause_duration_ms,
            )
            for row in stored_rows
            if row.learner_id == query.learner_id
            and query.start_at_utc <= row.session_start_time < query.end_at_utc
        )

    boundary.history.side_effect = read_history
    response = boundary.client.post(f"{ROOT}/reading-sessions", json=data)
    assert response.status_code == 201
    boundary.insert_session.assert_called_once()
    row = boundary.insert_session.call_args.args[1]
    receipt = response.json()
    assert receipt == {
        "id": str(row.id),
        "client_session_id": data["client_session_id"],
        "created": True,
    }

    progress = boundary.client.get(progress_url, params=PARAMS)
    assert progress.status_code == 200
    projection = progress.json()
    assert projection["included_session_count"] == 1
    (context,) = projection["contexts"]
    metrics = {metric["metric_name"]: metric for metric in context["metrics"]}
    # The fixture records 90 correct of 100 attempted words and four active minutes.
    accuracy = metrics["reading_accuracy"]
    assert accuracy["unit"] == "proportion"
    assert Decimal(accuracy["latest_value"]) == Decimal("0.90")
    fluency = metrics["reading_fluency_wpm"]
    assert fluency["unit"] == "words_per_minute"
    assert Decimal(fluency["latest_value"]) == Decimal("25.00")
    hesitation = metrics["hesitation_rate_per_word"]
    assert hesitation["first_value"] is None
    assert hesitation["latest_value"] is None
    assert hesitation["evidence_state"] == "no_observations"

    lookup.return_value = row
    retry = boundary.client.post(f"{ROOT}/reading-sessions", json=data)
    assert retry.status_code == 200
    assert retry.json() == receipt | {"created": False}
    progress_after_retry = boundary.client.get(progress_url, params=PARAMS)
    assert progress_after_retry.status_code == 200
    assert progress_after_retry.json()["included_session_count"] == 1
    boundary.insert_session.assert_called_once()


def test_ingestion_requires_consent_and_does_not_commit(boundary, monkeypatch):
    lookup = prepare_ingestion(boundary, monkeypatch, consent=False)
    response = boundary.client.post(f"{ROOT}/reading-sessions", json=payload(boundary))
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "consent_required"
    lookup.assert_not_called()
    boundary.insert_session.assert_not_called()
    boundary.db.commit.assert_not_called()


def test_ingestion_preserves_measured_zero_hesitations(boundary, monkeypatch):
    prepare_ingestion(boundary, monkeypatch)
    data = payload(boundary) | {"hesitation_count": 0}
    response = boundary.client.post(f"{ROOT}/reading-sessions", json=data)
    assert response.status_code == 201
    row = boundary.insert_session.call_args.args[1]
    assert row.hesitation_count == 0
    assert row.calculated_hesitation_rate == Decimal("0.0000")


@pytest.mark.parametrize(
    "changes", [{"words_correct": 101}, {"active_duration_ms": 300_001}, {"consent": True}]
)
def test_invalid_ingestion_is_rejected_without_write(boundary, monkeypatch, changes):
    lookup = prepare_ingestion(boundary, monkeypatch)
    data = payload(boundary) | changes
    response = boundary.client.post(f"{ROOT}/reading-sessions", json=data)
    assert response.status_code == 422
    lookup.assert_not_called()
    boundary.insert_session.assert_not_called()
    boundary.db.commit.assert_not_called()
    boundary.db.add.assert_not_called()


def test_ingestion_denies_unrelated_learner_before_write(boundary, monkeypatch):
    lookup = prepare_ingestion(boundary, monkeypatch)
    boundary.profile.learner_user_id = uuid4()
    response = boundary.client.post(f"{ROOT}/reading-sessions", json=payload(boundary))
    assert response.status_code == 404
    lookup.assert_not_called()
    boundary.insert_session.assert_not_called()
    boundary.db.commit.assert_not_called()
    boundary.db.add.assert_not_called()


def test_commit_failure_never_reports_success_or_database_details(boundary, monkeypatch):
    prepare_ingestion(boundary, monkeypatch)
    boundary.db.commit.side_effect = SQLAlchemyError("private SQL and connection details")
    response = boundary.client.post(f"{ROOT}/reading-sessions", json=payload(boundary))
    assert response.status_code == 503
    assert "private" not in response.text
    assert response.headers["cache-control"] == "no-store"


def test_unavailable_consent_never_reads_history(boundary):
    allow_test_identity(boundary)

    def unavailable(*_args):
        raise RuntimeError("private consent failure")

    boundary.app.dependency_overrides[get_learning_support_consent_checker] = lambda: unavailable
    response = boundary.client.get(f"{ROOT}/learners/{boundary.learner_id}/progress", params=PARAMS)
    assert response.status_code == 503
    assert "private" not in response.text
    boundary.history.assert_not_called()


@pytest.mark.parametrize("role,suffix", PATHS)
def test_empty_history_stays_empty_for_every_role(boundary, role, suffix):
    allow_test_identity(boundary, role)
    boundary.history.return_value = ()
    response = boundary.client.get(f"{ROOT}/learners/{boundary.learner_id}/{suffix}", params=PARAMS)
    assert response.status_code == 200
    data = response.json()
    assert data["included_session_count"] == 0
    assert data.get("contexts", data.get("partitions")) == []


def test_openapi_lists_role_specific_responses_and_bearer_security(application):
    spec = application.openapi()
    for _, suffix in PATHS:
        operation = spec["paths"][f"{ROOT}/learners/{{learner_id}}/{suffix}"]["get"]
        assert operation["security"] == [{"HTTPBearer": []}]
        assert operation["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]
    operation = spec["paths"][f"{ROOT}/reading-sessions"]["post"]
    assert operation["security"] == [{"HTTPBearer": []}]
    assert "201" in operation["responses"]


def _report_model(boundary, monkeypatch, mode="valid"):
    import json

    import httpx

    from app.modules.learner_modelling import live_reports
    from app.modules.learner_modelling.ollama_transport import OllamaNarrativeProvider

    calls = []
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("READBUDDY_LOCAL_REPORTS_ENABLED", "1")

    def handler(request):
        calls.append(request)
        assert str(request.url) == "http://127.0.0.1:11434/api/chat"
        evidence = json.loads(json.loads(request.content)["messages"][1]["content"])
        assert str(boundary.learner_id) not in request.content.decode()
        if mode == "offline":
            raise httpx.ConnectError("PRIVATE")
        if mode == "timeout":
            raise httpx.ReadTimeout("PRIVATE")
        draft = {
            "schema_version": evidence["schema_version"],
            "report_fingerprint": evidence["report_fingerprint"],
            "statements": evidence["approved_statements"],
        }
        if mode == "invented":
            draft["statements"][0]["text"] = "Reading ability improved by 99 percent"
        return httpx.Response(
            200,
            json={
                "model": "qwen3:4b",
                "done": True,
                "done_reason": "stop",
                "message": {
                    "role": "assistant",
                    "content": "malformed" if mode == "malformed" else json.dumps(draft),
                },
            },
        )

    monkeypatch.setattr(
        live_reports,
        "configured_provider",
        lambda req: OllamaNarrativeProvider(
            request=req, enabled=True, transport=httpx.MockTransport(handler)
        ),
    )
    return calls


def test_ai_report_uses_authorized_current_evidence_and_validates_real_http_adapter(
    boundary, monkeypatch
):
    allow_test_identity(boundary)
    calls = _report_model(boundary, monkeypatch)
    response = boundary.client.post(
        f"{ROOT}/learners/{boundary.learner_id}/ai-report", params=PARAMS
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "validated_narrative"
    assert body["learner_id"] == str(boundary.learner_id)
    assert body["evidence"]["included_session_count"] == 1
    assert body["narrative"]["statements"] == body["approved_request"]["approved_statements"]
    assert len(calls) == 1 and boundary.history.call_count == 2
    boundary.db.commit.assert_not_called()
    assert response.headers["cache-control"] == "no-store"
    assert (
        "post"
        in boundary.client.get("/openapi.json").json()["paths"][
            f"{ROOT}/learners/{{learner_id}}/ai-report"
        ]
    )


@pytest.mark.parametrize("case", ["unauthenticated", "consent", "guardian", "other_learner"])
def test_ai_report_denials_never_contact_model(boundary, monkeypatch, case):
    calls = _report_model(boundary, monkeypatch)
    if case != "unauthenticated":
        allow_test_identity(
            boundary,
            role="guardian" if case == "guardian" else "learner",
            consent=case != "consent",
        )
    if case == "other_learner":
        boundary.profile.learner_user_id = uuid4()
    response = boundary.client.post(
        f"{ROOT}/learners/{boundary.learner_id}/ai-report", params=PARAMS
    )
    assert (
        response.status_code
        == {"unauthenticated": 401, "consent": 403, "guardian": 404, "other_learner": 404}[case]
    )
    assert not calls
    boundary.history.assert_not_called()


@pytest.mark.parametrize("mode", ["offline", "timeout", "invented", "malformed"])
def test_ai_report_model_failures_return_no_report_or_private_details(boundary, monkeypatch, mode):
    allow_test_identity(boundary)
    calls = _report_model(boundary, monkeypatch, mode)
    response = boundary.client.post(
        f"{ROOT}/learners/{boundary.learner_id}/ai-report", params=PARAMS
    )
    assert response.status_code == 503 and len(calls) == 1
    assert response.json()["error"]["code"] == "ai_report_unavailable"
    assert "PRIVATE" not in response.text and "narrative" not in response.text


def test_ai_report_rechecks_consent_after_model_wait(boundary, monkeypatch):
    from app.core.exceptions import SecurityError

    allow_test_identity(boundary)
    calls = _report_model(boundary, monkeypatch)
    checks = []

    def consent(*_):
        checks.append(True)
        if len(checks) > 1:
            raise SecurityError(403, "consent_required", "Consent required")

    boundary.app.dependency_overrides[get_learning_support_consent_checker] = lambda: consent
    response = boundary.client.post(
        f"{ROOT}/learners/{boundary.learner_id}/ai-report", params=PARAMS
    )
    assert response.status_code == 403 and len(calls) == 1
    assert "narrative" not in response.text


def test_ai_report_default_configuration_is_closed_and_bad_period_rejected(boundary, monkeypatch):
    allow_test_identity(boundary)
    monkeypatch.delenv("READBUDDY_LOCAL_REPORTS_ENABLED", raising=False)
    response = boundary.client.post(
        f"{ROOT}/learners/{boundary.learner_id}/ai-report", params=PARAMS
    )
    assert response.status_code == 503
    response = boundary.client.post(
        f"{ROOT}/learners/{boundary.learner_id}/ai-report",
        params={**PARAMS, "end_at_utc": PARAMS["start_at_utc"]},
    )
    assert response.status_code == 422


def test_ai_report_rejects_evidence_changed_during_generation(boundary, monkeypatch):
    from app.modules.learner_modelling import api_adapters

    allow_test_identity(boundary)
    _report_model(boundary, monkeypatch)
    original = api_adapters._read_learner_progress
    calls = []

    def read(*args, **kwargs):
        result = original(*args, **kwargs)
        calls.append(True)
        return (
            result if len(calls) == 1 else result.model_copy(update={"included_session_count": 2})
        )

    monkeypatch.setattr(api_adapters, "_read_learner_progress", read)
    response = boundary.client.post(
        f"{ROOT}/learners/{boundary.learner_id}/ai-report", params=PARAMS
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "report_evidence_changed"
    assert "narrative" not in response.text


@pytest.mark.parametrize("environment,enabled", [("production", "1"), ("development", "0")])
def test_ai_report_requires_explicit_development_enablement(
    boundary, monkeypatch, environment, enabled
):
    allow_test_identity(boundary)
    monkeypatch.setenv("APP_ENV", environment)
    monkeypatch.setenv("READBUDDY_LOCAL_REPORTS_ENABLED", enabled)
    response = boundary.client.post(
        f"{ROOT}/learners/{boundary.learner_id}/ai-report", params=PARAMS
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "ai_report_unavailable"


def test_ai_report_rejects_remote_model_destination_before_transport(boundary, monkeypatch):
    import httpx

    allow_test_identity(boundary)
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("READBUDDY_LOCAL_REPORTS_ENABLED", "1")
    monkeypatch.setenv("OLLAMA_REPORT_BASE_URL", "https://not-approved.example")
    transport = MagicMock()
    monkeypatch.setattr(httpx, "AsyncHTTPTransport", transport)
    response = boundary.client.post(
        f"{ROOT}/learners/{boundary.learner_id}/ai-report", params=PARAMS
    )
    assert response.status_code == 503
    transport.assert_not_called()
