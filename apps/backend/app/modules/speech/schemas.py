"""Strict request and response schemas for guided oral reading."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, StrictStr, model_validator

from app.core.schemas import Schema

ConditionMode = Literal["no_audio", "fixed_speed", "adaptive_audio"]
WordTag = Literal["correct", "skipped", "repeated", "mispronounced", "hesitation"]
ScaffoldingActionType = Literal["slow_speed", "replay_word", "segment_sentence", "syllable_hint"]


class SpeechSessionStartRequest(Schema):
    target_text: Annotated[StrictStr, Field(min_length=1, max_length=50_000)]
    condition_mode: ConditionMode
    material_id: UUID | None = None
    revision_id: UUID | None = None
    simplification_session_id: UUID | None = None
    initial_speech_rate: Annotated[float, Field(ge=0.5, le=2.0)] = 1.0


class WordTimestampInput(Schema):
    word: Annotated[StrictStr, Field(min_length=1, max_length=100)]
    start_ms: Annotated[int, Field(strict=True, ge=0)]
    end_ms: Annotated[int, Field(strict=True, ge=0)]

    @model_validator(mode="after")
    def validate_order(self) -> "WordTimestampInput":
        if self.end_ms < self.start_ms:
            raise ValueError("end_ms must not precede start_ms")
        return self


class SpeechAttemptRequest(Schema):
    segment_text: Annotated[StrictStr, Field(min_length=1, max_length=50_000)]
    transcript: Annotated[StrictStr, Field(max_length=50_000)] | None = None
    word_timestamps: list[WordTimestampInput] = Field(default_factory=list, max_length=10_000)
    pause_durations_ms: list[Annotated[int, Field(strict=True, ge=0, le=600_000)]] = Field(
        default_factory=list, max_length=10_000
    )
    replay_count: Annotated[int, Field(strict=True, ge=0, le=100)] = 0
    duration_ms: Annotated[int, Field(strict=True, ge=0, le=3_600_000)] = 0
    language_tag: Annotated[StrictStr, Field(min_length=2, max_length=35)] = "en"


class SpeechSessionCompleteRequest(Schema):
    total_duration_ms: Annotated[int, Field(strict=True, ge=0, le=86_400_000)]
    replay_count: Annotated[int, Field(strict=True, ge=0, le=100)] = 0


class DifficultWordPracticeRequest(Schema):
    transcript: Annotated[StrictStr, Field(max_length=1_000)] = ""
    hesitation_ms: Annotated[int, Field(strict=True, ge=0, le=600_000)] | None = None


class SpeechSessionStartResponse(Schema):
    id: UUID
    learner_id: UUID
    condition_mode: ConditionMode
    status: Literal["in_progress"]
    target_word_count: Annotated[int, Field(ge=1)]
    current_speech_rate: Annotated[float, Field(ge=0.5, le=2.0)]
    created_at: AwareDatetime


class AlignedWordResponse(Schema):
    position: Annotated[int, Field(ge=0)]
    target_word: StrictStr | None
    normalized_target: StrictStr | None
    spoken_word: StrictStr | None
    normalized_spoken: StrictStr | None
    tag: WordTag
    similarity: Annotated[float, Field(ge=0.0, le=1.0)]
    phonetic_match: bool
    is_hesitation: bool
    pause_before_ms: Annotated[int, Field(ge=0)] | None


class ScaffoldingActionResponse(Schema):
    action: ScaffoldingActionType
    reason: StrictStr
    message: StrictStr
    target_word: StrictStr | None = None
    target_rate: Annotated[float, Field(ge=0.5, le=2.0)] | None = None
    syllable_chunks: list[StrictStr] = Field(default_factory=list)


class SpeechAttemptMetrics(Schema):
    words_attempted: Annotated[int, Field(ge=0)]
    words_correct: Annotated[int, Field(ge=0)]
    target_word_count: Annotated[int, Field(ge=0)]
    accuracy_score: Annotated[float, Field(ge=0.0, le=1.0)]
    wer_score: Annotated[float, Field(ge=0.0)]
    wcpm: Annotated[float, Field(ge=0.0)]
    hesitation_count: Annotated[int, Field(ge=0)]
    pause_count: Annotated[int, Field(ge=0)]
    total_pause_duration_ms: Annotated[int, Field(ge=0)]


class SpeechAttemptResponse(Schema):
    session_id: UUID
    attempt_number: Annotated[int, Field(ge=1)]
    transcript: StrictStr
    provider_name: StrictStr
    words: list[AlignedWordResponse]
    metrics: SpeechAttemptMetrics
    scaffolding_actions: list[ScaffoldingActionResponse]
    next_scaffolding_action: ScaffoldingActionResponse | None
    next_speech_rate: Annotated[float, Field(ge=0.5, le=2.0)]
    encouraging_message: StrictStr


class DifficultWordResponse(Schema):
    id: UUID
    word_text: StrictStr
    error_count: Annotated[int, Field(ge=0)]
    replay_count: Annotated[int, Field(ge=0)]
    hesitation_count: Annotated[int, Field(ge=0)]
    practice_attempt_count: Annotated[int, Field(ge=0)]
    last_error_type: Literal["skipped", "repeated", "mispronounced", "hesitation"] | None
    is_mastered: bool


class DifficultWordListResponse(Schema):
    items: list[DifficultWordResponse]


class DifficultWordPracticeResponse(Schema):
    word_id: UUID
    target_word: StrictStr
    spoken_word: StrictStr | None
    accurate: bool
    is_mastered: bool
    practice_attempt_count: Annotated[int, Field(ge=0)]
    message: StrictStr


class ReadingSessionIngestPayload(Schema):
    schema_version: Literal["1"]
    source: Literal["component_3_oral_reading"]
    session_id: UUID
    learner_id: UUID
    actor_user_id: UUID
    material_id: UUID | None
    revision_id: UUID | None
    simplification_session_id: UUID | None
    condition_mode: ConditionMode
    started_at: AwareDatetime
    completed_at: AwareDatetime
    target_word_count: Annotated[int, Field(ge=1)]
    words_attempted: Annotated[int, Field(ge=0)]
    words_correct: Annotated[int, Field(ge=0)]
    accuracy_score: Annotated[float, Field(ge=0.0, le=1.0)]
    wer_score: Annotated[float, Field(ge=0.0)]
    wcpm: Annotated[float, Field(ge=0.0)]
    hesitation_count: Annotated[int, Field(ge=0)]
    pause_count: Annotated[int, Field(ge=0)]
    replay_count: Annotated[int, Field(ge=0)]
    total_duration_ms: Annotated[int, Field(ge=0)]


class SpeechSessionSummary(Schema):
    id: UUID
    learner_id: UUID
    condition_mode: ConditionMode
    status: Literal["completed"]
    started_at: AwareDatetime
    completed_at: AwareDatetime
    target_word_count: Annotated[int, Field(ge=1)]
    words_attempted: Annotated[int, Field(ge=0)]
    words_correct: Annotated[int, Field(ge=0)]
    accuracy_score: Annotated[float, Field(ge=0.0, le=1.0)]
    wer_score: Annotated[float, Field(ge=0.0)]
    wcpm: Annotated[float, Field(ge=0.0)]
    hesitation_count: Annotated[int, Field(ge=0)]
    pause_count: Annotated[int, Field(ge=0)]
    replay_count: Annotated[int, Field(ge=0)]
    total_duration_ms: Annotated[int, Field(ge=0)]


class SpeechSessionCompleteResponse(Schema):
    session: SpeechSessionSummary
    reading_session_ingest_payload: ReadingSessionIngestPayload
