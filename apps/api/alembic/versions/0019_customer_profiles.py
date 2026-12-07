"""add scoped CRM customer profiles

Revision ID: 0019_customer_profiles
Revises: 0018_staff_invitations
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0019_customer_profiles'
down_revision: Union[str, None] = '0018_staff_invitations'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'customer_profiles',
        sa.Column('id', sa.UUID(), primary_key=True, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('business_id', sa.UUID(), sa.ForeignKey('businesses.id', ondelete='CASCADE'), nullable=False),
        sa.Column('customer_id', sa.UUID(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('tags', sa.JSON(), nullable=False, server_default='[]'),
        sa.Column('encrypted_private_notes', sa.Text()),
        sa.Column('blocked', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.UniqueConstraint('business_id', 'customer_id', name='uq_customer_profile_business_customer'),
    )


def downgrade() -> None:
    op.drop_table('customer_profiles')
