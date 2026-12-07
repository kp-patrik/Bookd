"""add Stripe payment lifecycle and webhook records

Revision ID: 0011_stripe_payments
Revises: 0010_booking_staff_integrity
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0011_stripe_payments'
down_revision: Union[str, None] = '0010_booking_staff_integrity'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE TYPE payment_status_v2 AS ENUM ('requires_payment', 'succeeded', 'failed', 'refunded', 'partially_refunded')")
    op.execute("ALTER TABLE payments ALTER COLUMN status DROP DEFAULT")
    op.execute(
        "ALTER TABLE payments ALTER COLUMN status TYPE payment_status_v2 "
        "USING CASE status::text "
        "WHEN 'pending' THEN 'requires_payment'::payment_status_v2 "
        "WHEN 'authorized' THEN 'succeeded'::payment_status_v2 "
        "WHEN 'captured' THEN 'succeeded'::payment_status_v2 "
        "ELSE status::text::payment_status_v2 END"
    )
    op.execute("DROP TYPE payment_status")
    op.execute("ALTER TYPE payment_status_v2 RENAME TO payment_status")
    op.execute("ALTER TABLE payments ALTER COLUMN status SET DEFAULT 'requires_payment'::payment_status")
    op.add_column('payments', sa.Column('amount_minor', sa.Integer(), nullable=False, server_default='0'))
    op.execute("UPDATE payments SET amount_minor = ROUND(amount * 100)")
    op.alter_column('payments', 'amount_minor', server_default=None)
    op.add_column('refunds', sa.Column('amount_minor', sa.Integer(), nullable=False, server_default='0'))
    op.add_column('refunds', sa.Column('idempotency_key', sa.String(length=128), nullable=True))
    op.execute("UPDATE refunds SET amount_minor = ROUND(amount * 100), idempotency_key = 'legacy-' || id::text")
    op.alter_column('refunds', 'amount_minor', server_default=None)
    op.alter_column('refunds', 'idempotency_key', nullable=False)
    op.create_unique_constraint('uq_refunds_idempotency_key', 'refunds', ['idempotency_key'])
    op.create_table(
        'webhook_events',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('provider', sa.String(length=32), nullable=False),
        sa.Column('event_id', sa.String(length=255), nullable=False),
        sa.Column('event_type', sa.String(length=120), nullable=False),
        sa.Column('payload', sa.JSON(), nullable=False),
        sa.Column('processed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('failed_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('event_id'),
    )


def downgrade() -> None:
    op.drop_table('webhook_events')
    op.drop_constraint('uq_refunds_idempotency_key', 'refunds', type_='unique')
    op.drop_column('refunds', 'idempotency_key')
    op.drop_column('refunds', 'amount_minor')
    op.drop_column('payments', 'amount_minor')
    op.execute("CREATE TYPE payment_status_v1 AS ENUM ('pending', 'authorized', 'captured', 'failed', 'refunded', 'partially_refunded')")
    op.execute("ALTER TABLE payments ALTER COLUMN status DROP DEFAULT")
    op.execute(
        "ALTER TABLE payments ALTER COLUMN status TYPE payment_status_v1 "
        "USING CASE status::text "
        "WHEN 'requires_payment' THEN 'pending'::payment_status_v1 "
        "WHEN 'succeeded' THEN 'captured'::payment_status_v1 "
        "ELSE status::text::payment_status_v1 END"
    )
    op.execute("DROP TYPE payment_status")
    op.execute("ALTER TYPE payment_status_v1 RENAME TO payment_status")
    op.execute("ALTER TABLE payments ALTER COLUMN status SET DEFAULT 'pending'::payment_status")
