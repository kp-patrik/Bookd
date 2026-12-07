"""add expiring staff invitations

Revision ID: 0018_staff_invitations
Revises: 0017_dashboard_services
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0018_staff_invitations'
down_revision: Union[str, None] = '0017_dashboard_services'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'staff_invitations',
        sa.Column('id', sa.UUID(), primary_key=True, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('business_id', sa.UUID(), sa.ForeignKey('businesses.id', ondelete='CASCADE'), nullable=False),
        sa.Column('email', sa.String(320), nullable=False),
        sa.Column('role', sa.Enum('customer', 'owner', 'manager', 'staff', name='staff_invitation_role'), nullable=False),
        sa.Column('token_hash', sa.String(64), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('used_at', sa.DateTime(timezone=True)),
        sa.UniqueConstraint('token_hash', name='uq_staff_invitation_token'),
    )


def downgrade() -> None:
    op.drop_table('staff_invitations')
    op.execute('DROP TYPE staff_invitation_role')
