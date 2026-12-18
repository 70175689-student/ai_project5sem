"""Add error_message to lectures.

Revision ID: 0007_add_lecture_error_message
Revises: 0006_add_lecture_publish_fields
Create Date: 2026-12-12

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0007_add_lecture_error_message"
down_revision: Union[str, Sequence[str], None] = "0006_add_lecture_publish_fields"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("lectures", sa.Column("error_message", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("lectures", "error_message")
