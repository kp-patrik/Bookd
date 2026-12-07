"""add PostgreSQL search indexes

Revision ID: 0007_search_indexes
Revises: 0006_outbox_idempotency
Create Date: 2026-10-28
"""
from typing import Sequence, Union

from alembic import op

revision: str = '0007_search_indexes'
down_revision: Union[str, None] = '0006_outbox_idempotency'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute('CREATE EXTENSION IF NOT EXISTS pg_trgm')
    op.execute("CREATE INDEX IF NOT EXISTS ix_businesses_name_trgm ON businesses USING gin (name gin_trgm_ops)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_services_name_trgm ON services USING gin (name gin_trgm_ops)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_bookings_customer_starts_at ON bookings (customer_id, starts_at DESC)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_waitlist_matching ON waitlist_entries (business_id, service_id, preferred_date, status, created_at)")


def downgrade() -> None:
    op.execute('DROP INDEX IF EXISTS ix_waitlist_matching')
    op.execute('DROP INDEX IF EXISTS ix_bookings_customer_starts_at')
    op.execute('DROP INDEX IF EXISTS ix_services_name_trgm')
    op.execute('DROP INDEX IF EXISTS ix_businesses_name_trgm')
