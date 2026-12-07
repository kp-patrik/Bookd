"""add notification retry scheduling

Revision ID: 0015_notification_retry_backoff
Revises: 0014_notifications_delivery
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0015_notification_retry_backoff'
down_revision: Union[str, None] = '0014_notifications_delivery'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('notification_deliveries', sa.Column('next_attempt_at', sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column('notification_deliveries', 'next_attempt_at')
