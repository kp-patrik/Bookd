"""add configurable perk limits and ledger award keys

Revision ID: 0003_perk_engine_controls
Revises: 0002_add_user_password_hash
Create Date: 2026-10-28
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0003_perk_engine_controls'
down_revision: Union[str, None] = '0002_add_user_password_hash'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('perk_rules', sa.Column('daily_customer_limit', sa.Integer(), nullable=True))
    op.add_column('perk_rules', sa.Column('daily_business_limit', sa.Integer(), nullable=True))
    op.add_column('perk_ledger', sa.Column('award_key', sa.String(length=255), nullable=True))
    op.execute("UPDATE perk_ledger SET award_key = 'legacy:' || id::text WHERE award_key IS NULL")
    op.alter_column('perk_ledger', 'award_key', nullable=False)
    op.create_unique_constraint('uq_perk_ledger_award_key', 'perk_ledger', ['award_key'])


def downgrade() -> None:
    op.drop_constraint('uq_perk_ledger_award_key', 'perk_ledger', type_='unique')
    op.drop_column('perk_ledger', 'award_key')
    op.drop_column('perk_rules', 'daily_business_limit')
    op.drop_column('perk_rules', 'daily_customer_limit')
