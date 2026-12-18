"""Add study_files table.

Revision ID: 0009_add_study_files
Revises: 0008_add_cleaned_transcript_and_progress
Create Date: 2026-12-16

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0009_add_study_files"
down_revision: Union[str, Sequence[str], None] = "0008_add_cleaned_transcript_and_progress"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "study_files",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("file_path", sa.String(length=500), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_study_files_id", "study_files", ["id"])
    op.create_index("ix_study_files_user_id", "study_files", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_study_files_user_id", table_name="study_files")
    op.drop_index("ix_study_files_id", table_name="study_files")
    op.drop_table("study_files")
