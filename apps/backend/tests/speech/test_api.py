from collections.abc import Iterator
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import Settings
from app.core.exceptions import register_exception_handlers
from app.db.session import get_session
from app.modules.auth.dependencies import get_current_principal
from app.modules.speech import router as speech_router
from app.modules.speech.asr.base import ASRTranscriptionResult, AudioUpload
from app.modules.speech.asr.provider import AdaptiveASRProvider
from app.modules.speech.router import router
from app.modules.speech.schemas import (
    AlignedWordResponse,
    DifficultWordListResponse,
    DifficultWordPracticeResponse,
    ReadingSessionIngestPayload,
    SpeechAttemptMetrics,
    SpeechAttemptResponse,
    SpeechSessionCompleteRequest,
    SpeechSessionCompleteResponse,
    SpeechSessionStartResponse,
    SpeechSessionSummary,
)


class FakeDatabase:
    def rollback(self) -> None:
        return None


class FakeProvider:
    def __init__(self) -> None:
        self.audio: AudioUpload | None = None

    def transcribe(self, **kwargs: object) -> ASRTranscriptionResult:
        audio = kwargs.get("audio")
        if isinstance(audio, AudioUpload):
            self.audio = audio
        return ASRTranscriptionResult(
            transcript=str(kwargs.get("transcript") or "hello there"),
            provider_name="test_provider",
        )


@pytest.fixture
def api_client() -> Iterator[TestClient]:
    settings = Settings(
        _env_file=None,
        app_env="test",
        database_url=SecretStr("postgresql+psycopg://test:unused@127.0.0.1:1/speech_test"),
        jwt_signing_key=SecretStr("synthetic-test-signing-key-never-use-in-production"),
    )
    application = FastAPI()
    application.state.settings = settings
    application.include_router(router, prefix="/api/v1/speech")
    register_exception_handlers(application)
    application.dependency_overrides[get_session] = FakeDatabase
    application.dependency_overrides[get_current_principal] = lambda: object()
    with TestClient(application) as client:
        yield client
    application.dependency_overrides.clear()


def test_start_endpoint_uses_strict_schema_and_returns_created_session(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    learner_id = uuid4()
    response_model = SpeechSessionStartResponse(
        id=uuid4(),
        learner_id=learner_id,
        condition_mode="adaptive_audio",
        status="in_progress",
        target_word_count=2,
        current_speech_rate=1.0,
        created_at="2026-01-01T00:00:00Z",
    )
    monkeypatch.setattr(speech_router.service, "start_session", lambda *args: response_model)

    response = api_client.post(
        f"/api/v1/speech/learners/{learner_id}/sessions",
        json={"target_text": "hello there", "condition_mode": "adaptive_audio"},
    )

    assert response.status_code == 201
    assert response.json()["id"] == str(response_model.id)
    assert response.headers["cache-control"] == "no-store"
    invalid = api_client.post(
        f"/api/v1/speech/learners/{learner_id}/sessions",
        json={
            "target_text": "hello there",
            "condition_mode": "adaptive_audio",
            "unexpected": True,
        },
    )
    assert invalid.status_code == 422


def test_attempt_endpoint_accepts_client_transcript_fallback(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    learner_id, session_id = uuid4(), uuid4()
    monkeypatch.setattr(speech_router.service, "authorize_attempt", lambda *args: None)
    monkeypatch.setattr(speech_router.service, "authorize_segment", lambda *args: None)
    monkeypatch.setattr(
        speech_router,
        "build_asr_provider",
        lambda settings: FakeProvider(),
    )
    response_model = SpeechAttemptResponse(
        session_id=session_id,
        attempt_number=1,
        transcript="hello there",
        provider_name="test_provider",
        words=[
            AlignedWordResponse(
                position=0,
                target_word="hello",
                normalized_target="hello",
                spoken_word="hello",
                normalized_spoken="hello",
                tag="correct",
                similarity=1.0,
                phonetic_match=True,
                is_hesitation=False,
                pause_before_ms=None,
            )
        ],
        metrics=SpeechAttemptMetrics(
            words_attempted=2,
            words_correct=2,
            target_word_count=2,
            accuracy_score=1.0,
            wer_score=0.0,
            wcpm=60.0,
            hesitation_count=0,
            pause_count=0,
            total_pause_duration_ms=0,
        ),
        scaffolding_actions=[],
        next_scaffolding_action=None,
        next_speech_rate=1.0,
        encouraging_message="Great reading!",
    )
    monkeypatch.setattr(speech_router.service, "record_attempt", lambda *args: response_model)

    response = api_client.post(
        f"/api/v1/speech/learners/{learner_id}/sessions/{session_id}/attempts",
        json={
            "segment_text": "hello there",
            "transcript": "hello there",
            "word_timestamps": [
                {"word": "hello", "start_ms": 0, "end_ms": 300},
                {"word": "there", "start_ms": 400, "end_ms": 700},
            ],
        },
    )

    assert response.status_code == 200
    assert response.json()["provider_name"] == "test_provider"
    assert response.json()["metrics"]["words_correct"] == 2


def test_attempt_endpoint_accepts_multipart_audio_upload(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    learner_id, session_id = uuid4(), uuid4()
    monkeypatch.setattr(speech_router.service, "authorize_attempt", lambda *args: None)
    monkeypatch.setattr(speech_router.service, "authorize_segment", lambda *args: None)
    provider = FakeProvider()
    monkeypatch.setattr(speech_router, "build_asr_provider", lambda settings: provider)
    response_model = SpeechAttemptResponse(
        session_id=session_id,
        attempt_number=1,
        transcript="hello there",
        provider_name="test_provider",
        words=[],
        metrics=SpeechAttemptMetrics(
            words_attempted=2,
            words_correct=2,
            target_word_count=2,
            accuracy_score=1.0,
            wer_score=0.0,
            wcpm=0.0,
            hesitation_count=0,
            pause_count=0,
            total_pause_duration_ms=0,
        ),
        scaffolding_actions=[],
        next_scaffolding_action=None,
        next_speech_rate=1.0,
        encouraging_message="Great reading!",
    )
    monkeypatch.setattr(speech_router.service, "record_attempt", lambda *args: response_model)

    response = api_client.post(
        f"/api/v1/speech/learners/{learner_id}/sessions/{session_id}/attempts",
        data={"segment_text": "hello there"},
        files={"audio": ("reading.webm", b"webm-audio", "audio/webm")},
    )

    assert response.status_code == 200
    assert provider.audio is not None
    assert provider.audio.data == b"webm-audio"
    assert provider.audio.content_type == "audio/webm"


def test_attempt_endpoint_parses_multipart_numeric_telemetry(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    learner_id, session_id = uuid4(), uuid4()
    monkeypatch.setattr(speech_router.service, "authorize_attempt", lambda *args: None)
    monkeypatch.setattr(speech_router.service, "authorize_segment", lambda *args: None)
    monkeypatch.setattr(speech_router, "build_asr_provider", lambda settings: FakeProvider())
    response_model = SpeechAttemptResponse(
        session_id=session_id,
        attempt_number=1,
        transcript="hello there",
        provider_name="test_provider",
        words=[],
        metrics=SpeechAttemptMetrics(
            words_attempted=2,
            words_correct=2,
            target_word_count=2,
            accuracy_score=1.0,
            wer_score=0.0,
            wcpm=0.0,
            hesitation_count=0,
            pause_count=0,
            total_pause_duration_ms=0,
        ),
        scaffolding_actions=[],
        next_scaffolding_action=None,
        next_speech_rate=1.0,
        encouraging_message="Great reading!",
    )
    monkeypatch.setattr(speech_router.service, "record_attempt", lambda *args: response_model)

    response = api_client.post(
        f"/api/v1/speech/learners/{learner_id}/sessions/{session_id}/attempts",
        data={"segment_text": "hello there", "replay_count": "2", "duration_ms": "1200"},
        files={"audio": ("reading.webm", b"webm-audio", "audio/webm")},
    )

    assert response.status_code == 200


def test_difficult_word_list_and_practice_endpoints(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    learner_id, word_id = uuid4(), uuid4()
    list_scopes: list[bool] = []

    def list_difficult_words(
        _db: object,
        _principal: object,
        _learner_id: UUID,
        *,
        all_sessions: bool = False,
    ) -> DifficultWordListResponse:
        list_scopes.append(all_sessions)
        return DifficultWordListResponse(items=[])

    monkeypatch.setattr(speech_router.service, "list_difficult_words", list_difficult_words)
    monkeypatch.setattr(
        speech_router.service,
        "practice_difficult_word",
        lambda *args: DifficultWordPracticeResponse(
            word_id=word_id,
            target_word="reading",
            spoken_word="reading",
            accurate=True,
            is_mastered=True,
            practice_attempt_count=3,
            message="Wonderful! You said 'reading' clearly.",
        ),
    )

    words = api_client.get(f"/api/v1/speech/learners/{learner_id}/difficult-words")
    all_words = api_client.get(
        f"/api/v1/speech/learners/{learner_id}/difficult-words?all_sessions=true"
    )
    practice = api_client.post(
        f"/api/v1/speech/learners/{learner_id}/difficult-words/{word_id}/practice",
        json={"transcript": "reading"},
    )
    invalid = api_client.post(
        f"/api/v1/speech/learners/{learner_id}/difficult-words/{word_id}/practice",
        json={"transcript": "reading", "unknown": True},
    )

    assert words.status_code == 200
    assert words.json() == {"items": []}
    assert all_words.status_code == 200
    assert list_scopes == [False, True]
    assert practice.status_code == 200
    assert practice.json()["is_mastered"] is True
    assert invalid.status_code == 422


def test_complete_endpoint_returns_component_four_ingest_payload(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    learner_id, session_id, actor_id = uuid4(), uuid4(), uuid4()
    now = datetime(2026, 1, 1, tzinfo=UTC)
    summary = SpeechSessionSummary(
        id=session_id,
        learner_id=learner_id,
        condition_mode="adaptive_audio",
        status="completed",
        started_at=now,
        completed_at=now,
        target_word_count=2,
        words_attempted=2,
        words_correct=2,
        accuracy_score=1.0,
        wer_score=0.0,
        wcpm=60.0,
        hesitation_count=0,
        pause_count=0,
        replay_count=0,
        total_duration_ms=2_000,
    )
    ingest = ReadingSessionIngestPayload(
        schema_version="1",
        source="component_3_oral_reading",
        session_id=session_id,
        learner_id=learner_id,
        actor_user_id=actor_id,
        material_id=None,
        revision_id=None,
        simplification_session_id=None,
        condition_mode="adaptive_audio",
        started_at=now,
        completed_at=now,
        target_word_count=2,
        words_attempted=2,
        words_correct=2,
        accuracy_score=1.0,
        wer_score=0.0,
        wcpm=60.0,
        hesitation_count=0,
        pause_count=0,
        replay_count=0,
        total_duration_ms=2_000,
    )
    received_payload: list[SpeechSessionCompleteRequest] = []

    def complete_session(
        _db: object,
        _principal: object,
        _learner_id: UUID,
        _session_id: UUID,
        payload: SpeechSessionCompleteRequest,
    ) -> SpeechSessionCompleteResponse:
        received_payload.append(payload)
        return SpeechSessionCompleteResponse(session=summary, reading_session_ingest_payload=ingest)

    monkeypatch.setattr(speech_router.service, "complete_session", complete_session)

    response = api_client.post(
        f"/api/v1/speech/learners/{learner_id}/sessions/{session_id}/complete",
        json={"total_duration_ms": 2_000, "replay_count": 3},
    )

    assert response.status_code == 200
    assert received_payload[0].replay_count == 3
    assert response.json()["reading_session_ingest_payload"]["schema_version"] == "1"
    assert response.json()["session"]["status"] == "completed"


def test_speech_endpoints_require_authenticated_principal(api_client: TestClient) -> None:
    api_client.app.dependency_overrides.pop(get_current_principal)

    response = api_client.get(f"/api/v1/speech/learners/{uuid4()}/difficult-words")

    assert response.status_code == 401


def test_attempt_endpoint_documents_json_and_multipart_inputs(api_client: TestClient) -> None:
    openapi = api_client.get("/openapi.json").json()
    path = openapi["paths"]["/api/v1/speech/learners/{learner_id}/sessions/{session_id}/attempts"][
        "post"
    ]

    assert set(path["requestBody"]["content"]) == {
        "application/json",
        "multipart/form-data",
    }


def test_asr_provider_uses_browser_transcript_without_server_asr() -> None:
    result = AdaptiveASRProvider().transcribe(
        transcript="  a short transcript  ",
        duration_ms=1_000,
    )

    assert result.transcript == "a short transcript"
    assert result.provider_name == "client_transcript"
    assert result.duration_ms == 1_000
