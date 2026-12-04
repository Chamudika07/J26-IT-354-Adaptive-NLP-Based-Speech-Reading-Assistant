"""Authenticated REST boundary for oral reading and pronunciation practice."""

import json
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException
from starlette.types import Message

from app.core.exceptions import SecurityError
from app.modules.auth.dependencies import Authenticated, Database, RuntimeSettings
from app.modules.speech import service
from app.modules.speech.alignment import WordTimestamp
from app.modules.speech.asr import (
    MAX_AUDIO_BYTES,
    ASRInputError,
    ASRUnavailableError,
    AudioUpload,
    build_asr_provider,
)
from app.modules.speech.schemas import (
    DifficultWordListResponse,
    DifficultWordPracticeRequest,
    DifficultWordPracticeResponse,
    SpeechAttemptRequest,
    SpeechAttemptResponse,
    SpeechSessionCompleteRequest,
    SpeechSessionCompleteResponse,
    SpeechSessionStartRequest,
    SpeechSessionStartResponse,
)

router = APIRouter()
MAX_REQUEST_BYTES = MAX_AUDIO_BYTES + 768 * 1024


def _private(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


def _invalid(status: int = 422, code: str = "validation_error") -> SecurityError:
    return SecurityError(status, code, "Invalid request")


async def _bounded_request(request: Request) -> Request:
    if request.headers.get("content-encoding", "identity").lower() != "identity":
        raise _invalid(415, "unsupported_media_type")
    try:
        content_length = int(request.headers.get("content-length", "0"))
    except ValueError as exc:
        raise _invalid() from exc
    if content_length < 0:
        raise _invalid()
    if content_length > MAX_REQUEST_BYTES:
        raise _invalid(413, "payload_too_large")

    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_REQUEST_BYTES:
            raise _invalid(413, "payload_too_large")
        body.extend(chunk)
    delivered = False

    async def receive() -> Message:
        nonlocal delivered
        if delivered:
            return {"type": "http.request", "body": b"", "more_body": False}
        delivered = True
        return {"type": "http.request", "body": bytes(body), "more_body": False}

    return Request(request.scope, receive)


def _decode_list_field(value: object) -> object:
    if not isinstance(value, str):
        return value
    try:
        return json.loads(value)
    except json.JSONDecodeError as exc:
        raise _invalid() from exc


async def _parse_attempt_request(
    request: Request,
) -> tuple[SpeechAttemptRequest, AudioUpload | None]:
    bounded = await _bounded_request(request)
    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    try:
        if content_type == "application/json":
            payload = SpeechAttemptRequest.model_validate(await bounded.json())
            audio = None
        elif content_type == "multipart/form-data":
            async with bounded.form(max_files=1, max_fields=10, max_part_size=256 * 1024) as form:
                allowed_fields = {
                    "segment_text",
                    "transcript",
                    "word_timestamps",
                    "pause_durations_ms",
                    "replay_count",
                    "duration_ms",
                    "language_tag",
                    "audio",
                }
                items = form.multi_items()
                if len({key for key, _ in items}) != len(items) or any(
                    key not in allowed_fields for key, _ in items
                ):
                    raise _invalid()
                values: dict[str, object] = {}
                audio = None
                for key, value in items:
                    if key == "audio":
                        if not isinstance(value, UploadFile):
                            raise _invalid()
                        data = await value.read(MAX_AUDIO_BYTES + 1)
                        if len(data) > MAX_AUDIO_BYTES:
                            raise _invalid(413, "payload_too_large")
                        audio = AudioUpload(
                            data=data,
                            content_type=value.content_type or "",
                            filename=value.filename or "segment.wav",
                        )
                    else:
                        values[key] = value
                for key in ("word_timestamps", "pause_durations_ms"):
                    if key in values:
                        values[key] = _decode_list_field(values[key])
                for key in ("replay_count", "duration_ms"):
                    field_value = values.get(key)
                    if isinstance(field_value, str):
                        try:
                            values[key] = int(field_value)
                        except ValueError as exc:
                            raise _invalid() from exc
                payload = SpeechAttemptRequest.model_validate(values)
        else:
            raise _invalid(415, "unsupported_media_type")
    except ValidationError as exc:
        raise _invalid() from exc
    except (HTTPException, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise _invalid() from exc

    has_transcript = payload.transcript is not None and bool(payload.transcript.strip())
    if (audio is None) == (not has_transcript):
        raise _invalid()
    if audio is not None and not has_transcript:
        payload = payload.model_copy(update={"transcript": None})
    return payload, audio


@router.post(
    "/learners/{learner_id}/sessions",
    response_model=SpeechSessionStartResponse,
    status_code=201,
)
def start_session(
    learner_id: UUID,
    payload: SpeechSessionStartRequest,
    principal: Authenticated,
    db: Database,
    response: Response,
) -> SpeechSessionStartResponse:
    _private(response)
    return service.start_session(db, principal, learner_id, payload)


@router.post(
    "/learners/{learner_id}/sessions/{session_id}/attempts",
    response_model=SpeechAttemptResponse,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["segment_text", "transcript"],
                        "properties": {
                            "segment_text": {"type": "string", "minLength": 1},
                            "transcript": {"type": "string"},
                            "word_timestamps": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "additionalProperties": False,
                                    "required": ["word", "start_ms", "end_ms"],
                                    "properties": {
                                        "word": {"type": "string"},
                                        "start_ms": {"type": "integer", "minimum": 0},
                                        "end_ms": {"type": "integer", "minimum": 0},
                                    },
                                },
                            },
                            "pause_durations_ms": {
                                "type": "array",
                                "items": {"type": "integer", "minimum": 0},
                            },
                            "replay_count": {"type": "integer", "minimum": 0},
                            "duration_ms": {"type": "integer", "minimum": 0},
                            "language_tag": {"type": "string"},
                        },
                    }
                },
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["segment_text"],
                        "properties": {
                            "segment_text": {"type": "string", "minLength": 1},
                            "transcript": {"type": "string"},
                            "audio": {"type": "string", "format": "binary"},
                            "word_timestamps": {"type": "string"},
                            "pause_durations_ms": {"type": "string"},
                            "replay_count": {"type": "integer", "minimum": 0},
                            "duration_ms": {"type": "integer", "minimum": 0},
                            "language_tag": {"type": "string"},
                        },
                    }
                },
            },
        }
    },
)
async def submit_attempt(
    learner_id: UUID,
    session_id: UUID,
    request: Request,
    principal: Authenticated,
    db: Database,
    settings: RuntimeSettings,
    response: Response,
) -> SpeechAttemptResponse:
    _private(response)
    await run_in_threadpool(service.authorize_attempt, db, principal, learner_id, session_id)
    await run_in_threadpool(db.rollback)
    payload, audio = await _parse_attempt_request(request)
    await run_in_threadpool(
        service.authorize_segment,
        db,
        principal,
        learner_id,
        session_id,
        payload.segment_text,
    )
    await run_in_threadpool(db.rollback)
    try:
        transcription = await run_in_threadpool(
            build_asr_provider(settings).transcribe,
            audio=audio,
            transcript=payload.transcript,
            word_timestamps=[
                WordTimestamp(word=item.word, start_ms=item.start_ms, end_ms=item.end_ms)
                for item in payload.word_timestamps
            ],
            language_tag=payload.language_tag,
            duration_ms=payload.duration_ms,
        )
    except ASRInputError as exc:
        raise _invalid() from exc
    except ASRUnavailableError as exc:
        raise SecurityError(503, "service_unavailable", "Service unavailable") from exc
    return await run_in_threadpool(
        service.record_attempt,
        db,
        principal,
        learner_id,
        session_id,
        payload,
        transcription,
    )


@router.post(
    "/learners/{learner_id}/sessions/{session_id}/complete",
    response_model=SpeechSessionCompleteResponse,
)
def complete_session(
    learner_id: UUID,
    session_id: UUID,
    payload: SpeechSessionCompleteRequest,
    principal: Authenticated,
    db: Database,
    response: Response,
) -> SpeechSessionCompleteResponse:
    _private(response)
    return service.complete_session(db, principal, learner_id, session_id, payload)


@router.get(
    "/learners/{learner_id}/difficult-words",
    response_model=DifficultWordListResponse,
)
def difficult_words(
    learner_id: UUID,
    principal: Authenticated,
    db: Database,
    response: Response,
    all_sessions: bool = Query(default=False),
) -> DifficultWordListResponse:
    _private(response)
    return service.list_difficult_words(
        db,
        principal,
        learner_id,
        all_sessions=all_sessions,
    )


@router.post(
    "/learners/{learner_id}/difficult-words/{word_id}/practice",
    response_model=DifficultWordPracticeResponse,
)
def practice_difficult_word(
    learner_id: UUID,
    word_id: UUID,
    payload: DifficultWordPracticeRequest,
    principal: Authenticated,
    db: Database,
    response: Response,
) -> DifficultWordPracticeResponse:
    _private(response)
    return service.practice_difficult_word(
        db,
        principal,
        learner_id,
        word_id,
        payload.transcript,
        payload.hesitation_ms,
    )
