"""Track pronunciation practice attempts on difficult words.

Revision ID: 0010_speech_practice_attempt_count
Revises: 0009_speech_oral_reading
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010_speech_practice_attempt_count"
down_revision: str | Sequence[str] | None = "0009_speech_oral_reading"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "learner_difficult_words",
        sa.Column(
            "practice_attempt_count",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
    )
    op.drop_constraint(
        op.f("ck_learner_difficult_words_counts_nonnegative"),
        "learner_difficult_words",
        type_="check",
    )
    op.create_check_constraint(
        op.f("ck_learner_difficult_words_counts_nonnegative"),
        "learner_difficult_words",
        "error_count >= 0 AND replay_count >= 0 AND hesitation_count >= 0 "
        "AND practice_attempt_count >= 0",
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("ck_learner_difficult_words_counts_nonnegative"),
        "learner_difficult_words",
        type_="check",
    )
    op.create_check_constraint(
        op.f("ck_learner_difficult_words_counts_nonnegative"),
        "learner_difficult_words",
        "error_count >= 0 AND replay_count >= 0 AND hesitation_count >= 0",
    )
    op.drop_column("learner_difficult_words", "practice_attempt_count")
