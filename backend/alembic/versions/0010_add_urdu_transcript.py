"""Add urdu_transcript_text to lectures.

Revision ID: 0010_add_urdu_transcript
Revises: 0009_add_study_files
Create Date: 2026-12-16

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0010_add_urdu_transcript"
down_revision: Union[str, Sequence[str], None] = "0009_add_study_files"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("lectures", sa.Column("urdu_transcript_text", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("lectures", "urdu_transcript_text")
