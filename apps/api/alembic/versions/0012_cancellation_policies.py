"""add cancellation policy fields

Revision ID: 0012_cancellation_policies
Revises: 0011_stripe_payments
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0012_cancellation_policies'
down_revision: Union[str, None] = '0011_stripe_payments'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('businesses', sa.Column('free_cancellation_hours', sa.Integer(), nullable=False, server_default='2'))
    op.add_column('businesses', sa.Column('deposit_percent', sa.Numeric(5, 2), nullable=False, server_default='0'))
    op.alter_column('businesses', 'free_cancellation_hours', server_default=None)
    op.alter_column('businesses', 'deposit_percent', server_default=None)


def downgrade() -> None:
    op.drop_column('businesses', 'deposit_percent')
    op.drop_column('businesses', 'free_cancellation_hours')
