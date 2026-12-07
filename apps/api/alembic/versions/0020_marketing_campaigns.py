"""add persisted marketing campaigns

Revision ID: 0020_marketing_campaigns
Revises: 0019_customer_profiles
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '0020_marketing_campaigns'
down_revision: Union[str, None] = '0019_customer_profiles'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'marketing_campaigns',
        sa.Column('id', sa.UUID(), primary_key=True, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True)),
        sa.Column('business_id', sa.UUID(), sa.ForeignKey('businesses.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(180), nullable=False),
        sa.Column('audience', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('channel', sa.String(20), nullable=False),
        sa.Column('status', sa.String(20), nullable=False, server_default='draft'),
        sa.Column('sent_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('open_count', sa.Integer(), nullable=False, server_default='0'),
    )


def downgrade() -> None:
    op.drop_table('marketing_campaigns')
