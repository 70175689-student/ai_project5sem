"""Add theme and language preferences to users.

Revision ID: 0013_add_user_preferences
Revises: 0012_add_segment_corrected_text
Create Date: 2026-12-17

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0013_add_user_preferences"
down_revision: Union[str, Sequence[str], None] = "0012_add_segment_corrected_text"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("theme", sa.String(length=20), nullable=False, server_default="system"))
    op.add_column("users", sa.Column("default_recording_lang", sa.String(length=20), nullable=False, server_default="ur-Latn"))
    op.add_column("users", sa.Column("default_notes_lang", sa.String(length=20), nullable=False, server_default="en"))


def downgrade() -> None:
    op.drop_column("users", "default_notes_lang")
    op.drop_column("users", "default_recording_lang")
    op.drop_column("users", "theme")
