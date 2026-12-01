"""Additive 0008 -> 0009 speech migration, constraints, preservation, and rollback."""

from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError


def _alembic_config(connection) -> Config:
    config = Config(str(Path(__file__).resolve().parents[2] / "alembic.ini"))
    config.attributes["connection"] = connection
    return config


@pytest.mark.integration
def test_speech_upgrade_downgrade_and_preservation(postgres_engine) -> None:
    with postgres_engine.begin() as connection:
        config = _alembic_config(connection)
        command.downgrade(config, "0008_pdf_text_extraction")
        before = set(inspect(connection).get_table_names())
        user_id, learner_id = uuid4(), uuid4()
        connection.execute(
            text(
                "INSERT INTO users(id, login_handle, password_hash, status) "
                "VALUES (:id, :login, 'synthetic', 'active')"
            ),
            {"id": user_id, "login": "synthetic_" + user_id.hex},
        )
        connection.execute(
            text(
                "INSERT INTO learner_profiles(id, display_name, created_by_user_id) "
                "VALUES (:id, 'Synthetic', :actor)"
            ),
            {"id": learner_id, "actor": user_id},
        )

        command.upgrade(config, "head")
        assert ScriptDirectory.from_config(config).get_heads() == ["0009_speech_oral_reading"]
        added = {
            "oral_reading_sessions",
            "oral_reading_attempts",
            "learner_difficult_words",
        }
        assert set(inspect(connection).get_table_names()) - before == added
        assert (
            connection.scalar(text("SELECT version_num FROM alembic_version"))
            == "0009_speech_oral_reading"
        )
        assert (
            connection.scalar(
                text("SELECT display_name FROM learner_profiles WHERE id = :id"),
                {"id": learner_id},
            )
            == "Synthetic"
        )
        command.check(config)

        session_id, attempt_id, difficult_id = uuid4(), uuid4(), uuid4()
        connection.execute(
            text(
                "INSERT INTO oral_reading_sessions "
                "(id, learner_id, actor_user_id, target_text, condition_mode, target_word_count) "
                "VALUES (:id, :learner, :actor, 'The quick fox jumps.', 'adaptive_audio', 4)"
            ),
            {"id": session_id, "learner": learner_id, "actor": user_id},
        )
        connection.execute(
            text(
                "INSERT INTO oral_reading_attempts "
                "(id, session_id, attempt_number, segment_text, asr_transcript, "
                "word_alignment_json, scaffolding_triggered, duration_ms) "
                "VALUES (:id, :session_id, 1, 'The quick fox jumps.', 'The quick foks jumps.', "
                '\'[{"word":"fox","tag":"mispronounced"}]\'::jsonb, '
                '\'[{"action":"slow_speed","rate":0.85}]\'::jsonb, 3200)'
            ),
            {"id": attempt_id, "session_id": session_id},
        )
        connection.execute(
            text(
                "INSERT INTO learner_difficult_words "
                "(id, learner_id, word_text, normalized_word, error_count, last_error_type) "
                "VALUES (:id, :learner, 'Fox', 'fox', 1, 'mispronounced')"
            ),
            {"id": difficult_id, "learner": learner_id},
        )

        command.downgrade(config, "0008_pdf_text_extraction")
        assert set(inspect(connection).get_table_names()) == before
        assert (
            connection.scalar(
                text("SELECT display_name FROM learner_profiles WHERE id = :id"),
                {"id": learner_id},
            )
            == "Synthetic"
        )
        command.upgrade(config, "head")
        command.check(config)
        connection.rollback()


@pytest.mark.integration
def test_speech_constraints_enforce_valid_ranges_and_jsonb_arrays(postgres_engine) -> None:
    with postgres_engine.begin() as connection:
        user_id, learner_id, session_id = uuid4(), uuid4(), uuid4()
        connection.execute(
            text(
                "INSERT INTO users(id, login_handle, password_hash, status) "
                "VALUES (:id, :login, 'synthetic', 'active')"
            ),
            {"id": user_id, "login": "synthetic_" + user_id.hex},
        )
        connection.execute(
            text(
                "INSERT INTO learner_profiles(id, display_name, created_by_user_id) "
                "VALUES (:id, 'Synthetic', :actor)"
            ),
            {"id": learner_id, "actor": user_id},
        )

        with pytest.raises(IntegrityError), connection.begin_nested():
            connection.execute(
                text(
                    "INSERT INTO oral_reading_sessions "
                    "(id, learner_id, actor_user_id, target_text, condition_mode, "
                    "target_word_count) VALUES (:id, :learner, :actor, 'Cat.', 'invalid_mode', 1)"
                ),
                {"id": uuid4(), "learner": learner_id, "actor": user_id},
            )

        with pytest.raises(IntegrityError), connection.begin_nested():
            connection.execute(
                text(
                    "INSERT INTO oral_reading_sessions "
                    "(id, learner_id, actor_user_id, target_text, condition_mode, "
                    "words_attempted, words_correct, target_word_count) "
                    "VALUES (:id, :learner, :actor, 'Cat.', 'no_audio', 2, 3, 1)"
                ),
                {"id": uuid4(), "learner": learner_id, "actor": user_id},
            )

        connection.execute(
            text(
                "INSERT INTO oral_reading_sessions "
                "(id, learner_id, actor_user_id, target_text, condition_mode, target_word_count) "
                "VALUES (:id, :learner, :actor, 'Cat.', 'fixed_speed', 1)"
            ),
            {"id": session_id, "learner": learner_id, "actor": user_id},
        )

        with pytest.raises(IntegrityError), connection.begin_nested():
            connection.execute(
                text(
                    "INSERT INTO oral_reading_attempts "
                    "(id, session_id, attempt_number, segment_text, word_alignment_json) "
                    "VALUES (:id, :session_id, 1, 'Cat.', '{}'::jsonb)"
                ),
                {"id": uuid4(), "session_id": session_id},
            )

        with pytest.raises(IntegrityError), connection.begin_nested():
            connection.execute(
                text(
                    "INSERT INTO learner_difficult_words "
                    "(id, learner_id, word_text, normalized_word, last_error_type) "
                    "VALUES (:id, :learner, 'Cat', 'Cat', 'skipped')"
                ),
                {"id": uuid4(), "learner": learner_id},
            )

        connection.rollback()
