"""Fixed synthetic HTTP generation: mocked Ollama, forbidden database access."""

import json
from unittest.mock import Mock

import httpx
import pytest
from sqlalchemy import Engine

from app.modules.learner_modelling import synthetic_reports
from app.modules.learner_modelling.ollama_transport import OllamaNarrativeProvider
from app.modules.learner_modelling.report_evidence import build_structured_report
from app.modules.learner_modelling.report_synthetic import build_synthetic_projection

PATH = "/api/v1/learner-modelling/demo/synthetic-ai-report"


@pytest.fixture(autouse=True)
def fixed_demo(application, monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("READBUDDY_SYNTHETIC_AI_REPORTS_ENABLED", "1")
    monkeypatch.setenv("OLLAMA_REPORT_BASE_URL", "http://127.0.0.1:11434")
    monkeypatch.setenv("OLLAMA_REPORT_MODEL", "qwen3:4b")
    application.state.settings.app_env = "development"
    monkeypatch.setattr(Engine, "connect", Mock(side_effect=AssertionError("No database access")))
    monkeypatch.setattr(
        httpx.AsyncHTTPTransport,
        "handle_async_request",
        Mock(side_effect=AssertionError("No network")),
    )


def model(monkeypatch, kind="valid"):
    expected = build_structured_report(build_synthetic_projection()).narrative_request
    calls = []

    def respond(request):
        calls.append(request)
        assert str(request.url) == "http://127.0.0.1:11434/api/chat"
        payload = json.loads(request.content)
        assert request.method == "POST" and payload["model"] == "qwen3:4b"
        assert json.loads(payload["messages"][1]["content"]) == expected.model_dump(mode="json")
        assert "learner_id" not in payload["messages"][1]["content"]
        if kind == "timeout":
            raise httpx.ReadTimeout("synthetic test")
        if kind == "offline":
            raise httpx.ConnectError("synthetic test")
        draft = {
            "schema_version": expected.schema_version,
            "report_fingerprint": expected.report_fingerprint,
            "statements": [s.model_dump() for s in expected.approved_statements],
        }
        if kind == "invented":
            draft["statements"][0]["text"] = "Invented improvement"
        return httpx.Response(
            200,
            json={
                "model": "qwen3:4b",
                "done": True,
                "done_reason": "stop",
                "message": {
                    "role": "assistant",
                    "content": "invalid" if kind == "malformed" else json.dumps(draft),
                },
            },
        )

    monkeypatch.setattr(
        synthetic_reports,
        "configured_provider",
        lambda: OllamaNarrativeProvider(
            request=expected, enabled=True, transport=httpx.MockTransport(respond)
        ),
    )
    return calls


def test_fixed_synthetic_success_without_identity_or_database(client, monkeypatch):
    calls = model(monkeypatch)
    response = client.post(PATH)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    data = response.json()
    assert data["synthetic"] is True and data["validated"] is True
    assert data["model"] == "qwen3:4b"
    assert "learner_id" not in data
    expected = build_structured_report(build_synthetic_projection()).narrative_request
    assert data["statements"] == [s.text for s in expected.approved_statements]
    assert len(calls) == 1


@pytest.mark.parametrize("gate", ["flag", "environment", "settings"])
def test_disabled_before_model(client, application, monkeypatch, gate):
    calls = model(monkeypatch)
    if gate == "flag":
        monkeypatch.delenv("READBUDDY_SYNTHETIC_AI_REPORTS_ENABLED")
    elif gate == "environment":
        monkeypatch.setenv("APP_ENV", "production")
    else:
        application.state.settings.app_env = "production"
    assert client.post(PATH).status_code == 404
    assert not calls


@pytest.mark.parametrize(
    "query,body", [("?learner_id=fictional", None), ("", {}), ("", {"measurements": [100]})]
)
def test_reject_all_browser_input(client, monkeypatch, query, body):
    calls = model(monkeypatch)
    kwargs = {} if body is None else {"json": body}
    assert client.post(PATH + query, **kwargs).status_code == 422
    assert not calls


@pytest.mark.parametrize("kind", ["timeout", "offline", "invented", "malformed"])
def test_safe_model_failure(client, monkeypatch, kind):
    model(monkeypatch, kind)
    response = client.post(PATH)
    assert response.status_code == 503
    assert "statements" not in response.json()
    assert "Invented improvement" not in response.text


def test_loopback_restriction(client, monkeypatch):
    monkeypatch.setenv("OLLAMA_REPORT_BASE_URL", "https://cloud.example")
    assert client.post(PATH).status_code == 503


def test_busy_rejects_without_generation(client, monkeypatch):
    calls = model(monkeypatch)
    monkeypatch.setattr(synthetic_reports._generation, "locked", lambda: True)
    assert client.post(PATH).status_code == 429
    assert not calls


def test_explicit_browser_origin(client, monkeypatch):
    calls = model(monkeypatch)
    origin = "http://localhost:8081"
    assert client.post(PATH, headers={"Origin": origin}).status_code == 403
    assert not calls
    monkeypatch.setenv("READBUDDY_SYNTHETIC_AI_WEB_ORIGIN", origin)
    result = client.post(PATH, headers={"Origin": origin})
    assert result.status_code == 200
    assert result.headers["access-control-allow-origin"] == origin
    assert "access-control-allow-credentials" not in result.headers
    assert len(calls) == 1


def test_longer_bounded_synthetic_timeout(client, monkeypatch):
    model(monkeypatch)
    monkeypatch.setenv("OLLAMA_REPORT_TIMEOUT_SECONDS", "120")
    assert client.post(PATH).status_code == 200
    monkeypatch.setenv("OLLAMA_REPORT_TIMEOUT_SECONDS", "121")
    assert client.post(PATH).status_code == 503
