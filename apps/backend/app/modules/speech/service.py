"""Authorized oral-reading workflows with explicit per-operation transactions."""

from dataclasses import asdict
from datetime import datetime
from typing import cast
from uuid import UUID

from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.core.exceptions import SecurityError
from app.modules.auth.contracts import Principal
from app.modules.auth.service import assert_protected_session_live, protect_principal_for_write
from app.modules.learners.service import (
    LearnerAction,
    assert_protected_learner_action_live,
    authorize_learner_action,
    authorize_learner_action_for_write,
)
from app.modules.speech import repository as repo
from app.modules.speech.alignment import (
    AlignedWord,
    AlignmentSummary,
    SingleWordPracticeResult,
    WordTimestamp,
    align_reading_segment,
    evaluate_single_word_practice,
    normalize_word,
    tokenize_words,
)
from app.modules.speech.asr.base import ASRTranscriptionResult
from app.modules.speech.models import (
    LearnerDifficultWord,
    OralReadingAttempt,
    OralReadingSession,
)
from app.modules.speech.scaffolding import ConditionMode, evaluate_scaffolding
from app.modules.speech.schemas import (
    AlignedWordResponse,
    DifficultWordListResponse,
    DifficultWordPracticeResponse,
    DifficultWordResponse,
    ReadingSessionIngestPayload,
    ScaffoldingActionResponse,
    SpeechAttemptMetrics,
    SpeechAttemptRequest,
    SpeechAttemptResponse,
    SpeechSessionCompleteRequest,
    SpeechSessionCompleteResponse,
    SpeechSessionStartRequest,
    SpeechSessionStartResponse,
    SpeechSessionSummary,
    WordTimestampInput,
)

_INTERACTION = LearnerAction.PERFORM_LEARNING_INTERACTION
_SINGLE_LETTER_FUNCTION_WORDS = frozenset({"a", "i"})


def not_found() -> SecurityError:
    return SecurityError(404, "not_found", "Resource not found")


def conflict() -> SecurityError:
    return SecurityError(409, "speech_session_conflict", "Reading session changed. Try again.")


def invalid() -> SecurityError:
    return SecurityError(422, "validation_error", "Invalid request")


def _authorize_session(
    db: Session, principal: Principal, learner_id: UUID, session_id: UUID
) -> OralReadingSession:
    authorize_learner_action(db, principal, learner_id, _INTERACTION)
    row = repo.session(db, learner_id, session_id)
    if row is None or row.actor_user_id != principal.user_id:
        raise not_found()
    return row


def authorize_attempt(
    db: Session, principal: Principal, learner_id: UUID, session_id: UUID
) -> None:
    """Preflight learner/session authorization before the route reads submitted audio."""
    row = _authorize_session(db, principal, learner_id, session_id)
    if row.status != "in_progress":
        raise conflict()


def authorize_segment(
    db: Session,
    principal: Principal,
    learner_id: UUID,
    session_id: UUID,
    segment_text: str,
) -> None:
    row = _authorize_session(db, principal, learner_id, session_id)
    if row.status != "in_progress":
        raise conflict()
    if not _is_session_segment(row.target_text, segment_text):
        raise invalid()


def _is_session_segment(target_text: str, segment_text: str) -> bool:
    target_words = " ".join(word.normalized for word in tokenize_words(target_text))
    segment_words = " ".join(word.normalized for word in tokenize_words(segment_text))
    return bool(segment_words) and f" {segment_words} " in f" {target_words} "


def _protect_write(db: Session, principal: Principal, learner_id: UUID) -> Principal:
    principal = protect_principal_for_write(db, principal)
    authorize_learner_action_for_write(db, principal, learner_id, _INTERACTION)
    return principal


def _recheck_write(db: Session, principal: Principal, learner_id: UUID) -> None:
    assert_protected_session_live(db, principal)
    assert_protected_learner_action_live(db, principal, learner_id, _INTERACTION)


def start_session(
    db: Session,
    principal: Principal,
    learner_id: UUID,
    payload: SpeechSessionStartRequest,
) -> SpeechSessionStartResponse:
    try:
        principal = _protect_write(db, principal, learner_id)
        _recheck_write(db, principal, learner_id)
        target_word_count = len(tokenize_words(payload.target_text))
        if target_word_count == 0:
            raise invalid()
        now = repo.now(db)
        row = OralReadingSession(
            learner_id=learner_id,
            actor_user_id=principal.user_id,
            material_id=payload.material_id,
            revision_id=payload.revision_id,
            simplification_session_id=payload.simplification_session_id,
            target_text=payload.target_text,
            condition_mode=payload.condition_mode,
            current_speech_rate=payload.initial_speech_rate,
            status="in_progress",
            target_word_count=target_word_count,
            created_at=now,
            updated_at=now,
        )
        repo.insert_session(db, row)
        response = SpeechSessionStartResponse(
            id=row.id,
            learner_id=row.learner_id,
            condition_mode=cast(ConditionMode, row.condition_mode),
            status="in_progress",
            target_word_count=row.target_word_count,
            current_speech_rate=row.current_speech_rate,
            created_at=row.created_at,
        )
        db.commit()
        return response
    except StaleDataError as exc:
        db.rollback()
        raise conflict() from exc
    except Exception:
        db.rollback()
        raise


def _word_timestamps(values: list[WordTimestampInput]) -> list[WordTimestamp]:
    return [
        WordTimestamp(word=value.word, start_ms=value.start_ms, end_ms=value.end_ms)
        for value in values
    ]


def _attempt_metrics(summary: AlignmentSummary) -> SpeechAttemptMetrics:
    return SpeechAttemptMetrics(
        words_attempted=summary.words_attempted,
        words_correct=summary.words_correct,
        target_word_count=summary.target_word_count,
        accuracy_score=summary.accuracy_score,
        wer_score=summary.wer_score,
        wcpm=summary.wcpm,
        hesitation_count=summary.hesitation_count,
        pause_count=summary.pause_count,
        total_pause_duration_ms=summary.total_pause_duration_ms,
    )


def _update_difficult_words(
    db: Session,
    learner_id: UUID,
    session_id: UUID,
    aligned_words: tuple[AlignedWord, ...],
    replay_count: int,
    now: datetime,
) -> None:
    tracked: dict[str, LearnerDifficultWord] = {}
    for word in aligned_words:
        word_text = word.target_word
        if word_text is None and word.tag == "repeated":
            word_text = word.spoken_word
        if word_text is None:
            continue
        pronunciation_error = word.tag in {"skipped", "repeated", "mispronounced"}
        if not pronunciation_error and not word.is_hesitation:
            continue
        normalized = normalize_word(word_text)
        if not normalized or len(normalized) > 100:
            continue
        if normalized in _SINGLE_LETTER_FUNCTION_WORDS and word.tag != "repeated":
            continue
        row = tracked.get(normalized)
        if row is None:
            row = repo.difficult_word_by_normalized(db, learner_id, normalized)
        if row is None:
            row = LearnerDifficultWord(
                learner_id=learner_id,
                word_text=word_text,
                normalized_word=normalized,
                error_count=0,
                replay_count=0,
                hesitation_count=0,
                practice_attempt_count=0,
                is_mastered=False,
                created_at=now,
                updated_at=now,
            )
            db.add(row)
        tracked[normalized] = row
        row.last_error_session_id = session_id
        if word.tag in {"skipped", "repeated", "mispronounced"}:
            row.error_count += 1
            row.last_error_type = word.tag
            row.is_mastered = False
        elif word.is_hesitation:
            row.last_error_type = "hesitation"
        row.hesitation_count += int(word.is_hesitation)
        row.replay_count += replay_count
        row.updated_at = now


def record_attempt(
    db: Session,
    principal: Principal,
    learner_id: UUID,
    session_id: UUID,
    payload: SpeechAttemptRequest,
    transcription: ASRTranscriptionResult,
) -> SpeechAttemptResponse:
    try:
        principal = _protect_write(db, principal, learner_id)
        row = repo.session(db, learner_id, session_id, lock=True)
        _recheck_write(db, principal, learner_id)
        if row is None or row.actor_user_id != principal.user_id:
            raise not_found()
        if row.status != "in_progress":
            raise conflict()

        duration_ms = payload.duration_ms or transcription.duration_ms or 0
        timestamps = list(transcription.word_timestamps) or _word_timestamps(
            payload.word_timestamps
        )
        if not _is_session_segment(row.target_text, payload.segment_text):
            raise invalid()
        summary = align_reading_segment(
            payload.segment_text,
            transcription.transcript,
            duration_ms=duration_ms,
            word_timestamps=timestamps,
            pause_durations_ms=payload.pause_durations_ms,
        )
        decision = evaluate_scaffolding(
            summary,
            condition_mode=cast(ConditionMode, row.condition_mode),
            current_speech_rate=row.current_speech_rate,
            replay_count=payload.replay_count,
        )
        now = repo.now(db)
        attempt_number = repo.next_attempt_number(db, row.id)
        action_payloads = [action.to_dict() for action in decision.actions]
        attempt = OralReadingAttempt(
            session_id=row.id,
            attempt_number=attempt_number,
            segment_text=payload.segment_text,
            asr_transcript=transcription.transcript,
            word_alignment_json=[asdict(word) for word in summary.aligned_words],
            scaffolding_triggered=action_payloads,
            duration_ms=duration_ms,
            created_at=now,
            updated_at=now,
        )
        repo.insert_attempt(db, attempt)
        _update_difficult_words(
            db,
            learner_id,
            session_id,
            summary.aligned_words,
            payload.replay_count,
            now,
        )
        row.words_attempted += summary.words_attempted
        row.words_correct += summary.words_correct
        row.hesitation_count += summary.hesitation_count
        row.pause_count += summary.pause_count
        row.replay_count += payload.replay_count
        row.total_duration_ms += duration_ms
        row.current_speech_rate = decision.next_speech_rate
        row.updated_at = now
        actions = [
            ScaffoldingActionResponse.model_validate(action.to_dict())
            for action in decision.actions
        ]
        response = SpeechAttemptResponse(
            session_id=row.id,
            attempt_number=attempt_number,
            transcript=transcription.transcript,
            provider_name=transcription.provider_name,
            words=[
                AlignedWordResponse.model_validate(asdict(word)) for word in summary.aligned_words
            ],
            metrics=_attempt_metrics(summary),
            scaffolding_actions=actions,
            next_scaffolding_action=actions[0] if actions else None,
            next_speech_rate=decision.next_speech_rate,
            encouraging_message=decision.encouraging_message,
        )
        db.commit()
        return response
    except StaleDataError as exc:
        db.rollback()
        raise conflict() from exc
    except Exception:
        db.rollback()
        raise


def list_difficult_words(
    db: Session,
    principal: Principal,
    learner_id: UUID,
    *,
    all_sessions: bool = False,
) -> DifficultWordListResponse:
    authorize_learner_action(db, principal, learner_id, _INTERACTION)
    if all_sessions:
        rows = repo.difficult_words(db, learner_id)
    else:
        session_id = repo.latest_session_id(db, learner_id)
        rows = (
            repo.difficult_words(db, learner_id, session_id=session_id)
            if session_id is not None
            else []
        )
    rows = [
        row
        for row in rows
        if row.normalized_word not in _SINGLE_LETTER_FUNCTION_WORDS
        or row.last_error_type == "repeated"
    ]
    return DifficultWordListResponse(
        items=[DifficultWordResponse.model_validate(row) for row in rows]
    )


def practice_difficult_word(
    db: Session,
    principal: Principal,
    learner_id: UUID,
    word_id: UUID,
    transcript: str,
    hesitation_ms: int | None,
) -> DifficultWordPracticeResponse:
    try:
        principal = _protect_write(db, principal, learner_id)
        row = repo.difficult_word(db, learner_id, word_id, lock=True)
        _recheck_write(db, principal, learner_id)
        if row is None:
            raise not_found()
        result: SingleWordPracticeResult = evaluate_single_word_practice(
            row.word_text, transcript, hesitation_ms=hesitation_ms
        )
        now = repo.now(db)
        row.practice_attempt_count += 1
        row.updated_at = now
        if result.accurate:
            row.is_mastered = True
            row.last_error_type = None
        else:
            row.error_count += 1
            row.last_error_type = result.error_type
            row.is_mastered = False
        row.hesitation_count += int(result.is_hesitation)
        message = (
            f"Wonderful! You said '{row.word_text}' clearly."
            if result.accurate
            else f"Nice try! Let's say '{row.word_text}' together once more."
        )
        response = DifficultWordPracticeResponse(
            word_id=row.id,
            target_word=row.word_text,
            spoken_word=result.spoken_word,
            accurate=result.accurate,
            is_mastered=row.is_mastered,
            practice_attempt_count=row.practice_attempt_count,
            message=message,
        )
        db.commit()
        return response
    except StaleDataError as exc:
        db.rollback()
        raise conflict() from exc
    except Exception:
        db.rollback()
        raise


def complete_session(
    db: Session,
    principal: Principal,
    learner_id: UUID,
    session_id: UUID,
    payload: SpeechSessionCompleteRequest,
) -> SpeechSessionCompleteResponse:
    try:
        principal = _protect_write(db, principal, learner_id)
        row = repo.session(db, learner_id, session_id, lock=True)
        _recheck_write(db, principal, learner_id)
        if row is None or row.actor_user_id != principal.user_id:
            raise not_found()
        if row.status != "in_progress":
            raise conflict()

        attempts = repo.attempts(db, row.id)
        word_errors = sum(
            1
            for attempt in attempts
            for word in attempt.word_alignment_json
            if word.get("tag") in {"skipped", "repeated", "mispronounced"}
        )
        accuracy = (
            min(1.0, row.words_correct / row.target_word_count) if row.target_word_count else 0.0
        )
        wer = word_errors / row.target_word_count if row.target_word_count else 0.0
        duration_ms = payload.total_duration_ms
        wcpm = row.words_correct / (duration_ms / 60_000.0) if duration_ms else 0.0
        now = repo.now(db)
        row.status = "completed"
        row.accuracy_score = round(accuracy, 4)
        row.wer_score = round(wer, 4)
        row.wcpm = round(wcpm, 2)
        row.total_duration_ms = duration_ms
        row.replay_count += payload.replay_count
        row.updated_at = now
        summary = SpeechSessionSummary(
            id=row.id,
            learner_id=row.learner_id,
            condition_mode=cast(ConditionMode, row.condition_mode),
            status="completed",
            started_at=row.created_at,
            completed_at=now,
            target_word_count=row.target_word_count,
            words_attempted=row.words_attempted,
            words_correct=row.words_correct,
            accuracy_score=row.accuracy_score,
            wer_score=row.wer_score,
            wcpm=row.wcpm,
            hesitation_count=row.hesitation_count,
            pause_count=row.pause_count,
            replay_count=row.replay_count,
            total_duration_ms=row.total_duration_ms,
        )
        ingest = ReadingSessionIngestPayload(
            schema_version="1",
            source="component_3_oral_reading",
            session_id=row.id,
            learner_id=row.learner_id,
            actor_user_id=row.actor_user_id,
            material_id=row.material_id,
            revision_id=row.revision_id,
            simplification_session_id=row.simplification_session_id,
            condition_mode=cast(ConditionMode, row.condition_mode),
            started_at=row.created_at,
            completed_at=now,
            target_word_count=row.target_word_count,
            words_attempted=row.words_attempted,
            words_correct=row.words_correct,
            accuracy_score=row.accuracy_score,
            wer_score=row.wer_score,
            wcpm=row.wcpm,
            hesitation_count=row.hesitation_count,
            pause_count=row.pause_count,
            replay_count=row.replay_count,
            total_duration_ms=row.total_duration_ms,
        )
        response = SpeechSessionCompleteResponse(
            session=summary, reading_session_ingest_payload=ingest
        )
        db.commit()
        return response
    except StaleDataError as exc:
        db.rollback()
        raise conflict() from exc
    except Exception:
        db.rollback()
        raise
