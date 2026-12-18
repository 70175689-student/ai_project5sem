"""Expand study_files for My Files processing.

Revision ID: 0015_expand_study_files
Revises: 0014_add_account_type
Create Date: 2026-12-17

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0015_expand_study_files"
down_revision: Union[str, Sequence[str], None] = "0014_add_account_type"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("study_files", sa.Column("file_type", sa.String(length=30), nullable=False, server_default="document"))
    op.add_column("study_files", sa.Column("action", sa.String(length=30), nullable=False, server_default="notes"))
    op.add_column("study_files", sa.Column("language", sa.String(length=20), nullable=False, server_default="en"))
    op.add_column("study_files", sa.Column("status", sa.String(length=30), nullable=False, server_default="completed"))
    op.add_column("study_files", sa.Column("progress_percent", sa.Integer(), nullable=False, server_default="100"))
    op.add_column("study_files", sa.Column("error_message", sa.Text(), nullable=True))
    op.add_column("study_files", sa.Column("original_text", sa.Text(), nullable=True))
    op.add_column("study_files", sa.Column("translated_text", sa.Text(), nullable=True))
    op.add_column("study_files", sa.Column("notes_json", sa.Text(), nullable=True))


def downgrade() -> None:
    for col in ["notes_json", "translated_text", "original_text", "error_message", "progress_percent", "status", "language", "action", "file_type"]:
        op.drop_column("study_files", col)
