"""Add cleaned_transcript_text and progress_percent to lectures.

Revision ID: 0008_add_cleaned_transcript_and_progress
Revises: 0007_add_lecture_error_message
Create Date: 2026-12-13

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0008_add_cleaned_transcript_and_progress"
down_revision: Union[str, Sequence[str], None] = "0007_add_lecture_error_message"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("lectures", sa.Column("progress_percent", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("lectures", sa.Column("cleaned_transcript_text", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("lectures", "cleaned_transcript_text")
    op.drop_column("lectures", "progress_percent")
