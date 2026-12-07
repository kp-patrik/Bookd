"""add transactional waitlist offer fields

Revision ID: 0004_waitlist_offers
Revises: 0003_perk_engine_controls
Create Date: 2026-10-28
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '0004_waitlist_offers'
down_revision: Union[str, None] = '0003_perk_engine_controls'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('waitlist_entries', sa.Column('offered_starts_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('waitlist_entries', sa.Column('offered_ends_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('waitlist_entries', sa.Column('notified_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('waitlist_entries', sa.Column('claimed_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('waitlist_entries', sa.Column('status', sa.String(length=32), server_default='waiting', nullable=False))
    op.add_column('waitlist_entries', sa.Column('offered_booking_id', postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key('fk_waitlist_offered_booking', 'waitlist_entries', 'bookings', ['offered_booking_id'], ['id'], ondelete='SET NULL')


def downgrade() -> None:
    op.drop_constraint('fk_waitlist_offered_booking', 'waitlist_entries', type_='foreignkey')
    op.drop_column('waitlist_entries', 'offered_booking_id')
    op.drop_column('waitlist_entries', 'status')
    op.drop_column('waitlist_entries', 'claimed_at')
    op.drop_column('waitlist_entries', 'notified_at')
    op.drop_column('waitlist_entries', 'offered_ends_at')
    op.drop_column('waitlist_entries', 'offered_starts_at')
