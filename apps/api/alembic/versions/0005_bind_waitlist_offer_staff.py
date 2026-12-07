"""bind waitlist offers to released specialist

Revision ID: 0005_bind_waitlist_offer_staff
Revises: 0004_waitlist_offers
Create Date: 2026-10-28
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '0005_bind_waitlist_offer_staff'
down_revision: Union[str, None] = '0004_waitlist_offers'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('waitlist_entries', sa.Column('offered_staff_id', postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key('fk_waitlist_offered_staff', 'waitlist_entries', 'staff', ['offered_staff_id'], ['id'], ondelete='SET NULL')


def downgrade() -> None:
    op.drop_constraint('fk_waitlist_offered_staff', 'waitlist_entries', type_='foreignkey')
    op.drop_column('waitlist_entries', 'offered_staff_id')
