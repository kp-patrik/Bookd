"""add race-safe perk balances and expiry fields

Revision ID: 0013_race_safe_perks
Revises: 0012_cancellation_policies
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0013_race_safe_perks'
down_revision: Union[str, None] = '0012_cancellation_policies'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute('CREATE EXTENSION IF NOT EXISTS pgcrypto')
    op.execute('ALTER TABLE referrals DROP CONSTRAINT IF EXISTS uq_referrals_code')
    op.execute('ALTER TABLE referrals DROP CONSTRAINT IF EXISTS referrals_code_key')
    op.create_table(
        'customer_points_balances',
        sa.Column('id', sa.UUID(), primary_key=True, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('customer_id', sa.UUID(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('points', sa.Integer(), server_default='0', nullable=False),
        sa.UniqueConstraint('customer_id', name='uq_customer_points_balance'),
    )
    op.create_table(
        'referral_invites',
        sa.Column('id', sa.UUID(), primary_key=True, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('owner_id', sa.UUID(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('code', sa.String(64), nullable=False),
        sa.UniqueConstraint('owner_id', name='uq_referral_invite_owner'),
        sa.UniqueConstraint('code', name='uq_referral_invite_code'),
    )
    op.create_table(
        'customer_tiers',
        sa.Column('id', sa.UUID(), primary_key=True, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('customer_id', sa.UUID(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('business_id', sa.UUID(), sa.ForeignKey('businesses.id', ondelete='CASCADE'), nullable=False),
        sa.Column('tier_id', sa.UUID(), sa.ForeignKey('tiers.id', ondelete='SET NULL')),
        sa.Column('points', sa.Integer(), server_default='0', nullable=False),
        sa.UniqueConstraint('customer_id', 'business_id', name='uq_customer_business_tier'),
    )
    op.add_column('perk_ledger', sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('perk_ledger', sa.Column('expired_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('reward_redemptions', sa.Column('idempotency_key', sa.String(128), nullable=True))
    op.create_unique_constraint('uq_reward_redemption_idempotency', 'reward_redemptions', ['idempotency_key'])
    op.execute("""
        INSERT INTO customer_points_balances (id, customer_id, points)
        SELECT gen_random_uuid(), customer_id, COALESCE(SUM(points), 0)
        FROM perk_ledger
        WHERE expired_at IS NULL
        GROUP BY customer_id
        ON CONFLICT (customer_id) DO NOTHING
    """)


def downgrade() -> None:
    op.create_unique_constraint('uq_referrals_code', 'referrals', ['code'])
    op.drop_constraint('uq_reward_redemption_idempotency', 'reward_redemptions', type_='unique')
    op.drop_column('reward_redemptions', 'idempotency_key')
    op.drop_column('perk_ledger', 'expired_at')
    op.drop_column('perk_ledger', 'expires_at')
    op.drop_table('customer_points_balances')
    op.drop_table('referral_invites')
    op.drop_table('customer_tiers')
