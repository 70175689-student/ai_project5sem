"""Add lecture status and transcript_segments table.

Revision ID: 0004_add_lecture_status_and_segments
Revises: 0003_add_classroom_join_code
Create Date: 2026-12-12

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_add_lecture_status_and_segments"
down_revision: Union[str, Sequence[str], None] = "0003_add_classroom_join_code"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "lectures",
        sa.Column("status", sa.String(length=30), nullable=False, server_default="pending"),
    )
    op.create_table(
        "transcript_segments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("lecture_id", sa.Integer(), sa.ForeignKey("lectures.id"), nullable=False),
        sa.Column("start_time", sa.Float(), nullable=False),
        sa.Column("end_time", sa.Float(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
    )
    op.create_index("ix_transcript_segments_id", "transcript_segments", ["id"])
    op.create_index("ix_transcript_segments_lecture_id", "transcript_segments", ["lecture_id"])


def downgrade() -> None:
    op.drop_index("ix_transcript_segments_lecture_id", table_name="transcript_segments")
    op.drop_index("ix_transcript_segments_id", table_name="transcript_segments")
    op.drop_table("transcript_segments")
    op.drop_column("lectures", "status")
