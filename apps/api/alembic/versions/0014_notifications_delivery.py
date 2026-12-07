"""add notification devices, preferences, delivery logs and dead letters

Revision ID: 0014_notifications_delivery
Revises: 0013_race_safe_perks
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0014_notifications_delivery'
down_revision: Union[str, None] = '0013_race_safe_perks'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('notifications', sa.Column('delivery_key', sa.String(255), nullable=True))
    op.create_unique_constraint('uq_notifications_delivery_key', 'notifications', ['delivery_key'])
    op.add_column('notification_preferences', sa.Column('quiet_hours_start', sa.Time(), nullable=True))
    op.add_column('notification_preferences', sa.Column('quiet_hours_end', sa.Time(), nullable=True))
    op.add_column('outbox_events', sa.Column('dead_lettered_at', sa.DateTime(timezone=True), nullable=True))
    op.create_table(
        'push_devices',
        sa.Column('id', sa.UUID(), primary_key=True, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('user_id', sa.UUID(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('expo_token', sa.String(255), nullable=False),
        sa.Column('platform', sa.String(20), nullable=False),
        sa.Column('active', sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column('last_seen_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint('expo_token', name='uq_push_device_token'),
    )
    op.create_table(
        'notification_deliveries',
        sa.Column('id', sa.UUID(), primary_key=True, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('notification_id', sa.UUID(), sa.ForeignKey('notifications.id', ondelete='CASCADE'), nullable=False),
        sa.Column('device_id', sa.UUID(), sa.ForeignKey('push_devices.id', ondelete='SET NULL')),
        sa.Column('channel', sa.String(20), nullable=False),
        sa.Column('status', sa.String(20), server_default='pending', nullable=False),
        sa.Column('attempts', sa.Integer(), server_default='0', nullable=False),
        sa.Column('provider_id', sa.String(255)),
        sa.Column('last_error', sa.Text()),
        sa.Column('sent_at', sa.DateTime(timezone=True)),
        sa.UniqueConstraint('notification_id', 'channel', 'device_id', name='uq_notification_delivery_target'),
    )


def downgrade() -> None:
    op.drop_table('notification_deliveries')
    op.drop_table('push_devices')
    op.drop_column('outbox_events', 'dead_lettered_at')
    op.drop_column('notification_preferences', 'quiet_hours_end')
    op.drop_column('notification_preferences', 'quiet_hours_start')
    op.drop_constraint('uq_notifications_delivery_key', 'notifications', type_='unique')
    op.drop_column('notifications', 'delivery_key')
