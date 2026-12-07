"""add service deposit percentage

Revision ID: 0017_dashboard_services
Revises: 0016_privacy_controls
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0017_dashboard_services'
down_revision: Union[str, None] = '0016_privacy_controls'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('services', sa.Column('deposit_percent', sa.Numeric(5, 2), server_default='0', nullable=False))


def downgrade() -> None:
    op.drop_column('services', 'deposit_percent')
