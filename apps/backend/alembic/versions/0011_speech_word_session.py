"""Associate difficult-word errors with their latest reading session."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011_speech_word_session"
down_revision: str | Sequence[str] | None = "0010_speech_practice_count"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "learner_difficult_words",
        sa.Column("last_error_session_id", sa.Uuid(), nullable=True),
    )
    op.create_foreign_key(
        "fk_difficult_word_last_error_session",
        "learner_difficult_words",
        "oral_reading_sessions",
        ["last_error_session_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_learner_difficult_words_session",
        "learner_difficult_words",
        ["learner_id", "last_error_session_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_learner_difficult_words_session",
        table_name="learner_difficult_words",
    )
    op.drop_constraint(
        "fk_difficult_word_last_error_session",
        "learner_difficult_words",
        type_="foreignkey",
    )
    op.drop_column("learner_difficult_words", "last_error_session_id")
