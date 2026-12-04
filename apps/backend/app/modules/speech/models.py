"""SQLAlchemy models for guided oral reading sessions, attempts, and difficult words."""

from typing import Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, VersionMixin


class OralReadingSession(UUIDPrimaryKeyMixin, TimestampMixin, VersionMixin, Base):
    """Guided oral reading session telemetry and scores; raw audio is never persisted."""

    __tablename__ = "oral_reading_sessions"
    __table_args__ = (
        CheckConstraint("row_version > 0", name="row_version_positive"),
        CheckConstraint(
            "length(btrim(target_text)) > 0 AND length(target_text) <= 50000",
            name="target_text_valid",
        ),
        CheckConstraint(
            "condition_mode IN ('no_audio', 'fixed_speed', 'adaptive_audio')",
            name="condition_mode_values",
        ),
        CheckConstraint(
            "current_speech_rate >= 0.5 AND current_speech_rate <= 2.0",
            name="speech_rate_range",
        ),
        CheckConstraint(
            "status IN ('in_progress', 'completed', 'abandoned')",
            name="status_values",
        ),
        CheckConstraint("target_word_count > 0", name="target_word_count_positive"),
        CheckConstraint(
            "words_attempted >= 0 AND words_correct >= 0 AND words_correct <= words_attempted",
            name="word_counts_valid",
        ),
        CheckConstraint(
            "hesitation_count >= 0 AND pause_count >= 0 AND replay_count >= 0 "
            "AND total_duration_ms >= 0",
            name="telemetry_counts_nonnegative",
        ),
        CheckConstraint(
            "accuracy_score IS NULL OR (accuracy_score >= 0.0 AND accuracy_score <= 1.0)",
            name="accuracy_score_range",
        ),
        CheckConstraint(
            "wer_score IS NULL OR wer_score >= 0.0",
            name="wer_score_nonnegative",
        ),
        CheckConstraint(
            "wcpm IS NULL OR wcpm >= 0.0",
            name="wcpm_nonnegative",
        ),
        Index(
            "ix_oral_reading_sessions_learner_history",
            "learner_id",
            text("created_at DESC"),
            text("id DESC"),
        ),
    )

    learner_id: Mapped[UUID] = mapped_column(
        ForeignKey("learner_profiles.id", ondelete="RESTRICT"),
        nullable=False,
    )
    actor_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    # Loose correlation IDs so oral reading works with raw text, C1 materials, or C2 sessions.
    material_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    revision_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    simplification_session_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )

    target_text: Mapped[str] = mapped_column(Text, nullable=False)
    condition_mode: Mapped[str] = mapped_column(String(24), nullable=False)
    current_speech_rate: Mapped[float] = mapped_column(
        Float, nullable=False, default=1.0, server_default=text("1.0")
    )
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="in_progress", server_default=text("'in_progress'")
    )

    words_attempted: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    words_correct: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    target_word_count: Mapped[int] = mapped_column(Integer, nullable=False)
    accuracy_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    wer_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    wcpm: Mapped[float | None] = mapped_column(Float, nullable=True)
    hesitation_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    pause_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    replay_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    total_duration_ms: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )


class OralReadingAttempt(UUIDPrimaryKeyMixin, TimestampMixin, VersionMixin, Base):
    """Segment-level oral reading attempt with word alignment tags and scaffolding actions."""

    __tablename__ = "oral_reading_attempts"
    __table_args__ = (
        UniqueConstraint(
            "session_id",
            "attempt_number",
            name="uq_oral_reading_attempts_session_attempt",
        ),
        CheckConstraint("row_version > 0", name="row_version_positive"),
        CheckConstraint("attempt_number > 0", name="attempt_number_positive"),
        CheckConstraint("length(btrim(segment_text)) > 0", name="segment_text_nonblank"),
        CheckConstraint(
            "jsonb_typeof(word_alignment_json) = 'array'",
            name="word_alignment_is_array",
        ),
        CheckConstraint(
            "jsonb_typeof(scaffolding_triggered) = 'array'",
            name="scaffolding_is_array",
        ),
        CheckConstraint("duration_ms >= 0", name="duration_ms_nonnegative"),
    )

    session_id: Mapped[UUID] = mapped_column(
        ForeignKey("oral_reading_sessions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    segment_text: Mapped[str] = mapped_column(Text, nullable=False)
    asr_transcript: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=text("''")
    )
    # Word alignment entries tagged: correct, skipped, repeated, mispronounced, hesitation.
    word_alignment_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    # JSONB array of scaffolding actions triggered: e.g. slow_speed, replay_word, segment_sentence.
    scaffolding_triggered: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    duration_ms: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )


class LearnerDifficultWord(UUIDPrimaryKeyMixin, TimestampMixin, VersionMixin, Base):
    """Per-learner vocabulary difficulty tracker updated across oral reading attempts."""

    __tablename__ = "learner_difficult_words"
    __table_args__ = (
        UniqueConstraint(
            "learner_id",
            "normalized_word",
            name="uq_learner_difficult_words_learner_word",
        ),
        CheckConstraint("row_version > 0", name="row_version_positive"),
        CheckConstraint("length(btrim(word_text)) > 0", name="word_text_nonblank"),
        CheckConstraint(
            "length(btrim(normalized_word)) > 0 "
            "AND normalized_word = lower(btrim(normalized_word))",
            name="normalized_word_valid",
        ),
        CheckConstraint(
            "error_count >= 0 AND replay_count >= 0 AND hesitation_count >= 0 "
            "AND practice_attempt_count >= 0",
            name="counts_nonnegative",
        ),
        CheckConstraint(
            "last_error_type IS NULL OR "
            "last_error_type IN ('skipped', 'repeated', 'mispronounced', 'hesitation')",
            name="last_error_type_values",
        ),
        Index(
            "ix_learner_difficult_words_active",
            "learner_id",
            "updated_at",
            postgresql_where=text("NOT is_mastered"),
        ),
        Index(
            "ix_learner_difficult_words_session",
            "learner_id",
            "last_error_session_id",
        ),
    )

    learner_id: Mapped[UUID] = mapped_column(
        ForeignKey("learner_profiles.id", ondelete="RESTRICT"),
        nullable=False,
    )
    last_error_session_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(
            "oral_reading_sessions.id",
            ondelete="SET NULL",
            name="fk_difficult_word_last_error_session",
        ),
        nullable=True,
    )
    word_text: Mapped[str] = mapped_column(String(100), nullable=False)
    normalized_word: Mapped[str] = mapped_column(String(100), nullable=False)
    error_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    replay_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    hesitation_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    practice_attempt_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    last_error_type: Mapped[str | None] = mapped_column(String(24), nullable=True)
    is_mastered: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
