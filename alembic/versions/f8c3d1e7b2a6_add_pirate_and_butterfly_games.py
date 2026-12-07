"""add pirate and butterfly game types

Revision ID: f8c3d1e7b2a6
Revises: e5b2c8f1a9d3
Create Date: 2026-12-07 14:30:00

"""
from typing import Sequence, Union

from alembic import op


revision: str = 'f8c3d1e7b2a6'
down_revision: Union[str, None] = 'e5b2c8f1a9d3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # O tipo gametype guarda os nomes do enum (MEMORY, MATH...).
    op.execute("ALTER TYPE gametype ADD VALUE IF NOT EXISTS 'PIRATE'")
    op.execute("ALTER TYPE gametype ADD VALUE IF NOT EXISTS 'BUTTERFLY'")


def downgrade() -> None:
    # O Postgres não remove valores de um enum; ficam sem uso.
    pass
