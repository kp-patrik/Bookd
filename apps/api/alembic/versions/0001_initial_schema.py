"""create normalized Bookd schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-10-28
"""
from typing import Sequence, Union

from alembic import op

from app.db.models import BaseModel

revision: str = '0001_initial_schema'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute('CREATE EXTENSION IF NOT EXISTS btree_gist')
    BaseModel.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    BaseModel.metadata.drop_all(bind=op.get_bind())
