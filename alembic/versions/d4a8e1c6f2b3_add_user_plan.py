"""add user plan

Revision ID: d4a8e1c6f2b3
Revises: c7e2f9a1b4d8
Create Date: 2026-11-27 17:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd4a8e1c6f2b3'
down_revision: Union[str, None] = 'c7e2f9a1b4d8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('users', sa.Column('plan', sa.String(length=20), nullable=False, server_default='free'))


def downgrade() -> None:
    op.drop_column('users', 'plan')
