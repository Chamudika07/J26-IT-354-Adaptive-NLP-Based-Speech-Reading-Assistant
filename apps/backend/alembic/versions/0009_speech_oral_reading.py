"""Component 3 speech oral reading sessions, attempts, and difficult word tracking.

Revision ID: 0009_speech_oral_reading
Revises: 0008_pdf_text_extraction
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009_speech_oral_reading"
down_revision: str | Sequence[str] | None = "0008_pdf_text_extraction"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "oral_reading_sessions",
        sa.Column("learner_id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=False),
        sa.Column("material_id", sa.Uuid(), nullable=True),
        sa.Column("revision_id", sa.Uuid(), nullable=True),
        sa.Column("simplification_session_id", sa.Uuid(), nullable=True),
        sa.Column("target_text", sa.Text(), nullable=False),
        sa.Column("condition_mode", sa.String(length=24), nullable=False),
        sa.Column(
            "current_speech_rate",
            sa.Float(),
            server_default=sa.text("1.0"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=16),
            server_default=sa.text("'in_progress'"),
            nullable=False,
        ),
        sa.Column("words_attempted", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("words_correct", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("target_word_count", sa.Integer(), nullable=False),
        sa.Column("accuracy_score", sa.Float(), nullable=True),
        sa.Column("wer_score", sa.Float(), nullable=True),
        sa.Column("wcpm", sa.Float(), nullable=True),
        sa.Column("hesitation_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("pause_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("replay_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("total_duration_ms", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("row_version", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "row_version > 0",
            name=op.f("ck_oral_reading_sessions_row_version_positive"),
        ),
        sa.CheckConstraint(
            "length(btrim(target_text)) > 0 AND length(target_text) <= 50000",
            name=op.f("ck_oral_reading_sessions_target_text_valid"),
        ),
        sa.CheckConstraint(
            "condition_mode IN ('no_audio', 'fixed_speed', 'adaptive_audio')",
            name=op.f("ck_oral_reading_sessions_condition_mode_values"),
        ),
        sa.CheckConstraint(
            "current_speech_rate >= 0.5 AND current_speech_rate <= 2.0",
            name=op.f("ck_oral_reading_sessions_speech_rate_range"),
        ),
        sa.CheckConstraint(
            "status IN ('in_progress', 'completed', 'abandoned')",
            name=op.f("ck_oral_reading_sessions_status_values"),
        ),
        sa.CheckConstraint(
            "target_word_count > 0",
            name=op.f("ck_oral_reading_sessions_target_word_count_positive"),
        ),
        sa.CheckConstraint(
            "words_attempted >= 0 AND words_correct >= 0 AND words_correct <= words_attempted",
            name=op.f("ck_oral_reading_sessions_word_counts_valid"),
        ),
        sa.CheckConstraint(
            "hesitation_count >= 0 AND pause_count >= 0 AND replay_count >= 0 "
            "AND total_duration_ms >= 0",
            name=op.f("ck_oral_reading_sessions_telemetry_counts_nonnegative"),
        ),
        sa.CheckConstraint(
            "accuracy_score IS NULL OR (accuracy_score >= 0.0 AND accuracy_score <= 1.0)",
            name=op.f("ck_oral_reading_sessions_accuracy_score_range"),
        ),
        sa.CheckConstraint(
            "wer_score IS NULL OR wer_score >= 0.0",
            name=op.f("ck_oral_reading_sessions_wer_score_nonnegative"),
        ),
        sa.CheckConstraint(
            "wcpm IS NULL OR wcpm >= 0.0",
            name=op.f("ck_oral_reading_sessions_wcpm_nonnegative"),
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name=op.f("fk_oral_reading_sessions_actor_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["learner_id"],
            ["learner_profiles.id"],
            name=op.f("fk_oral_reading_sessions_learner_id_learner_profiles"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_oral_reading_sessions")),
    )
    op.create_index(
        "ix_oral_reading_sessions_learner_history",
        "oral_reading_sessions",
        ["learner_id", sa.literal_column("created_at DESC"), sa.literal_column("id DESC")],
        unique=False,
    )
    op.create_index(
        op.f("ix_oral_reading_sessions_actor_user_id"),
        "oral_reading_sessions",
        ["actor_user_id"],
        unique=False,
    )

    op.create_table(
        "oral_reading_attempts",
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("segment_text", sa.Text(), nullable=False),
        sa.Column(
            "asr_transcript",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
        ),
        sa.Column(
            "word_alignment_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "scaffolding_triggered",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("duration_ms", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("row_version", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "row_version > 0",
            name=op.f("ck_oral_reading_attempts_row_version_positive"),
        ),
        sa.CheckConstraint(
            "attempt_number > 0",
            name=op.f("ck_oral_reading_attempts_attempt_number_positive"),
        ),
        sa.CheckConstraint(
            "length(btrim(segment_text)) > 0",
            name=op.f("ck_oral_reading_attempts_segment_text_nonblank"),
        ),
        sa.CheckConstraint(
            "jsonb_typeof(word_alignment_json) = 'array'",
            name=op.f("ck_oral_reading_attempts_word_alignment_is_array"),
        ),
        sa.CheckConstraint(
            "jsonb_typeof(scaffolding_triggered) = 'array'",
            name=op.f("ck_oral_reading_attempts_scaffolding_is_array"),
        ),
        sa.CheckConstraint(
            "duration_ms >= 0",
            name=op.f("ck_oral_reading_attempts_duration_ms_nonnegative"),
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["oral_reading_sessions.id"],
            name=op.f("fk_oral_reading_attempts_session_id_oral_reading_sessions"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_oral_reading_attempts")),
        sa.UniqueConstraint(
            "session_id",
            "attempt_number",
            name="uq_oral_reading_attempts_session_attempt",
        ),
    )

    op.create_table(
        "learner_difficult_words",
        sa.Column("learner_id", sa.Uuid(), nullable=False),
        sa.Column("word_text", sa.String(length=100), nullable=False),
        sa.Column("normalized_word", sa.String(length=100), nullable=False),
        sa.Column("error_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("replay_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("hesitation_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("last_error_type", sa.String(length=24), nullable=True),
        sa.Column("is_mastered", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("row_version", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "row_version > 0",
            name=op.f("ck_learner_difficult_words_row_version_positive"),
        ),
        sa.CheckConstraint(
            "length(btrim(word_text)) > 0",
            name=op.f("ck_learner_difficult_words_word_text_nonblank"),
        ),
        sa.CheckConstraint(
            "length(btrim(normalized_word)) > 0 "
            "AND normalized_word = lower(btrim(normalized_word))",
            name=op.f("ck_learner_difficult_words_normalized_word_valid"),
        ),
        sa.CheckConstraint(
            "error_count >= 0 AND replay_count >= 0 AND hesitation_count >= 0",
            name=op.f("ck_learner_difficult_words_counts_nonnegative"),
        ),
        sa.CheckConstraint(
            "last_error_type IS NULL OR "
            "last_error_type IN ('skipped', 'repeated', 'mispronounced', 'hesitation')",
            name=op.f("ck_learner_difficult_words_last_error_type_values"),
        ),
        sa.ForeignKeyConstraint(
            ["learner_id"],
            ["learner_profiles.id"],
            name=op.f("fk_learner_difficult_words_learner_id_learner_profiles"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_learner_difficult_words")),
        sa.UniqueConstraint(
            "learner_id",
            "normalized_word",
            name="uq_learner_difficult_words_learner_word",
        ),
    )
    op.create_index(
        "ix_learner_difficult_words_active",
        "learner_difficult_words",
        ["learner_id", "updated_at"],
        unique=False,
        postgresql_where=sa.text("NOT is_mastered"),
    )


def downgrade() -> None:
    op.drop_index("ix_learner_difficult_words_active", table_name="learner_difficult_words")
    op.drop_table("learner_difficult_words")
    op.drop_table("oral_reading_attempts")
    op.drop_index(
        op.f("ix_oral_reading_sessions_actor_user_id"),
        table_name="oral_reading_sessions",
    )
    op.drop_index(
        "ix_oral_reading_sessions_learner_history",
        table_name="oral_reading_sessions",
    )
    op.drop_table("oral_reading_sessions")
