"""add outbox and idempotency records

Revision ID: 0006_outbox_idempotency
Revises: 0005_bind_waitlist_offer_staff
Create Date: 2026-10-28
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '0006_outbox_idempotency'
down_revision: Union[str, None] = '0005_bind_waitlist_offer_staff'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'outbox_events',
        sa.Column('aggregate_type', sa.String(80), nullable=False),
        sa.Column('aggregate_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('event_type', sa.String(120), nullable=False),
        sa.Column('event_key', sa.String(255), nullable=False),
        sa.Column('payload', postgresql.JSONB(), nullable=False),
        sa.Column('published_at', sa.DateTime(timezone=True)),
        sa.Column('attempts', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('available_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint('aggregate_type', 'aggregate_id', 'event_type', 'event_key', name='uq_outbox_event_key'),
    )
    op.create_index('ix_outbox_pending_created_at', 'outbox_events', ['published_at', 'created_at'])
    op.create_table(
        'idempotency_records',
        sa.Column('scope', sa.String(120), nullable=False),
        sa.Column('idempotency_key', sa.String(128), nullable=False),
        sa.Column('request_hash', sa.String(64), nullable=False),
        sa.Column('status_code', sa.Integer(), nullable=False),
        sa.Column('response_body', postgresql.JSONB(), nullable=False),
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint('scope', 'idempotency_key', name='uq_idempotency_scope_key'),
    )


def downgrade() -> None:
    op.drop_table('idempotency_records')
    op.drop_index('ix_outbox_pending_created_at', table_name='outbox_events')
    op.drop_table('outbox_events')
