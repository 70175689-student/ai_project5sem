"""Add is_published and approved_at to lectures.

Revision ID: 0006_add_lecture_publish_fields
Revises: 0005_add_lecture_notes
Create Date: 2026-12-12

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0006_add_lecture_publish_fields"
down_revision: Union[str, Sequence[str], None] = "0005_add_lecture_notes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "lectures",
        sa.Column("is_published", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "lectures",
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("lectures", "approved_at")
    op.drop_column("lectures", "is_published")
