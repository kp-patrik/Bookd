"""require staff for active bookings

Revision ID: 0010_booking_staff_integrity
Revises: 0009_auth_lifecycle
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import text

revision: str = '0010_booking_staff_integrity'
down_revision: Union[str, None] = '0009_auth_lifecycle'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    invalid = op.get_bind().execute(text(
        "SELECT count(*) FROM bookings "
        "WHERE status IN ('held', 'confirmed') AND staff_id IS NULL"
    )).scalar_one()
    if invalid:
        raise RuntimeError(
            f'{invalid} active booking(s) have no staff_id; clean or cancel them before applying 0010'
        )
    op.add_column('business_hours', sa.Column('breaks', sa.JSON(), nullable=False, server_default='[]'))
    op.create_check_constraint(
        'ck_active_booking_staff_required',
        'bookings',
        "status NOT IN ('held', 'confirmed') OR staff_id IS NOT NULL",
    )


def downgrade() -> None:
    op.drop_constraint('ck_active_booking_staff_required', 'bookings', type_='check')
    op.drop_column('business_hours', 'breaks')
