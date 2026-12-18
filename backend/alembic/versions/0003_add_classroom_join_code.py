"""Add join_code to classrooms.

Revision ID: 0003_add_classroom_join_code
Revises: 0002_add_user_hashed_password
Create Date: 2026-12-12

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_add_classroom_join_code"
down_revision: Union[str, Sequence[str], None] = "0002_add_user_hashed_password"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "classrooms",
        sa.Column("join_code", sa.String(length=12), nullable=False, server_default=""),
    )
    op.create_index("ix_classrooms_join_code", "classrooms", ["join_code"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_classrooms_join_code", table_name="classrooms")
    op.drop_column("classrooms", "join_code")
