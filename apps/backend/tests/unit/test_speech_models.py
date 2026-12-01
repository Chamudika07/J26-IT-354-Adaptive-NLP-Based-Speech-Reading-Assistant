"""Unit checks for Component 3 speech ORM models without requiring PostgreSQL."""

from sqlalchemy import CheckConstraint, DateTime, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import JSONB

from app.modules.speech.models import (
    LearnerDifficultWord,
    OralReadingAttempt,
    OralReadingSession,
)


def test_speech_models_follow_foundation_mixins_and_naming() -> None:
    tables = (
        OralReadingSession.__table__,
        OralReadingAttempt.__table__,
        LearnerDifficultWord.__table__,
    )
    for table in tables:
        assert list(table.primary_key.columns.keys()) == ["id"]
        assert isinstance(table.c.id.type, Uuid)
        for col_name in ("created_at", "updated_at"):
            assert isinstance(table.c[col_name].type, DateTime)
            assert table.c[col_name].type.timezone
            assert not table.c[col_name].nullable
        assert "row_version" in table.c
        assert not table.c.row_version.nullable
        assert all(constraint.name for constraint in table.constraints)
        assert any(isinstance(c, CheckConstraint) for c in table.constraints)


def test_oral_reading_session_columns_and_fks() -> None:
    table = OralReadingSession.__table__
    expected_columns = {
        "id",
        "created_at",
        "updated_at",
        "row_version",
        "learner_id",
        "actor_user_id",
        "material_id",
        "revision_id",
        "simplification_session_id",
        "target_text",
        "condition_mode",
        "current_speech_rate",
        "status",
        "words_attempted",
        "words_correct",
        "target_word_count",
        "accuracy_score",
        "wer_score",
        "wcpm",
        "hesitation_count",
        "pause_count",
        "replay_count",
        "total_duration_ms",
    }
    assert expected_columns <= set(table.c.keys())
    assert table.c.material_id.nullable
    assert table.c.revision_id.nullable
    assert table.c.simplification_session_id.nullable
    assert {fk.target_fullname for fk in table.foreign_keys} == {
        "learner_profiles.id",
        "users.id",
    }
    assert all(fk.ondelete == "RESTRICT" for fk in table.foreign_keys)


def test_oral_reading_attempt_jsonb_and_uniqueness() -> None:
    table = OralReadingAttempt.__table__
    assert isinstance(table.c.word_alignment_json.type, JSONB)
    assert isinstance(table.c.scaffolding_triggered.type, JSONB)
    assert {fk.target_fullname for fk in table.foreign_keys} == {"oral_reading_sessions.id"}
    assert any(
        isinstance(c, UniqueConstraint) and c.name == "uq_oral_reading_attempts_session_attempt"
        for c in table.constraints
    )


def test_learner_difficult_word_columns_and_uniqueness() -> None:
    table = LearnerDifficultWord.__table__
    assert {fk.target_fullname for fk in table.foreign_keys} == {"learner_profiles.id"}
    assert any(
        isinstance(c, UniqueConstraint) and c.name == "uq_learner_difficult_words_learner_word"
        for c in table.constraints
    )
    assert "is_mastered" in table.c
    assert "practice_attempt_count" in table.c
    assert not table.c.is_mastered.nullable
