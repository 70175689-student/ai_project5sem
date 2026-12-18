"""Add lecture_notes table.

Revision ID: 0005_add_lecture_notes
Revises: 0004_add_lecture_status_and_segments
Create Date: 2026-12-12

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005_add_lecture_notes"
down_revision: Union[str, Sequence[str], None] = "0004_add_lecture_status_and_segments"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "lecture_notes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("lecture_id", sa.Integer(), sa.ForeignKey("lectures.id"), nullable=False),
        sa.Column("language", sa.String(length=20), nullable=False),
        sa.Column("content_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_lecture_notes_id", "lecture_notes", ["id"])
    op.create_index("ix_lecture_notes_lecture_id", "lecture_notes", ["lecture_id"])


def downgrade() -> None:
    op.drop_index("ix_lecture_notes_lecture_id", table_name="lecture_notes")
    op.drop_index("ix_lecture_notes_id", table_name="lecture_notes")
    op.drop_table("lecture_notes")
