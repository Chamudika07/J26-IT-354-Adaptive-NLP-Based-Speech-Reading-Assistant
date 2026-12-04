"""Queries and writes for speech-owned tables; services own transactions."""

from datetime import datetime
from typing import cast
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.speech.models import (
    LearnerDifficultWord,
    OralReadingAttempt,
    OralReadingSession,
)


def now(db: Session) -> datetime:
    return cast(datetime, db.scalar(select(func.clock_timestamp())))


def session(
    db: Session,
    learner_id: UUID,
    session_id: UUID,
    *,
    lock: bool = False,
) -> OralReadingSession | None:
    query = (
        select(OralReadingSession)
        .where(
            OralReadingSession.id == session_id,
            OralReadingSession.learner_id == learner_id,
        )
        .execution_options(populate_existing=True)
    )
    return db.scalar(query.with_for_update() if lock else query)


def attempts(db: Session, session_id: UUID) -> list[OralReadingAttempt]:
    return list(
        db.scalars(
            select(OralReadingAttempt)
            .where(OralReadingAttempt.session_id == session_id)
            .order_by(OralReadingAttempt.attempt_number)
        )
    )


def next_attempt_number(db: Session, session_id: UUID) -> int:
    return (
        db.scalar(
            select(func.coalesce(func.max(OralReadingAttempt.attempt_number), 0)).where(
                OralReadingAttempt.session_id == session_id
            )
        )
        or 0
    ) + 1


def latest_session_id(db: Session, learner_id: UUID) -> UUID | None:
    return db.scalar(
        select(OralReadingSession.id)
        .where(OralReadingSession.learner_id == learner_id)
        .order_by(OralReadingSession.created_at.desc(), OralReadingSession.id.desc())
        .limit(1)
    )


def insert_session(db: Session, row: OralReadingSession) -> None:
    db.add(row)
    db.flush()


def insert_attempt(db: Session, row: OralReadingAttempt) -> None:
    db.add(row)
    db.flush()


def difficult_word(
    db: Session, learner_id: UUID, identity: UUID, *, lock: bool = False
) -> LearnerDifficultWord | None:
    query = (
        select(LearnerDifficultWord)
        .where(
            LearnerDifficultWord.id == identity,
            LearnerDifficultWord.learner_id == learner_id,
        )
        .execution_options(populate_existing=True)
    )
    return db.scalar(query.with_for_update() if lock else query)


def difficult_word_by_normalized(
    db: Session, learner_id: UUID, normalized_word: str
) -> LearnerDifficultWord | None:
    return db.scalar(
        select(LearnerDifficultWord)
        .where(
            LearnerDifficultWord.learner_id == learner_id,
            LearnerDifficultWord.normalized_word == normalized_word,
        )
        .with_for_update()
    )


def difficult_words(
    db: Session,
    learner_id: UUID,
    *,
    session_id: UUID | None = None,
) -> list[LearnerDifficultWord]:
    filters = [
        LearnerDifficultWord.learner_id == learner_id,
        LearnerDifficultWord.is_mastered.is_(False),
    ]
    if session_id is not None:
        filters.append(LearnerDifficultWord.last_error_session_id == session_id)
    return list(
        db.scalars(
            select(LearnerDifficultWord)
            .where(*filters)
            .order_by(
                LearnerDifficultWord.error_count.desc(),
                LearnerDifficultWord.updated_at.desc(),
                LearnerDifficultWord.id,
            )
        )
    )
