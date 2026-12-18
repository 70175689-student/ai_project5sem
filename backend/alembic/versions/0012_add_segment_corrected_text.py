"""Add corrected_text to transcript_segments.

Revision ID: 0012_add_segment_corrected_text
Revises: 0011_add_previous_transcript
Create Date: 2026-12-16

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0012_add_segment_corrected_text"
down_revision: Union[str, Sequence[str], None] = "0011_add_previous_transcript"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("transcript_segments", sa.Column("corrected_text", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("transcript_segments", "corrected_text")
