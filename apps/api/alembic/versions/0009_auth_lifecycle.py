"""add sessions and otp challenges

Revision ID: 0009_auth_lifecycle
Revises: 0008_weekly_highlights
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0009_auth_lifecycle'
down_revision: Union[str, None] = '0008_weekly_highlights'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'sessions',
        sa.Column('id', sa.UUID(), primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('user_id', sa.UUID(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('device_id', sa.UUID(), sa.ForeignKey('devices.id', ondelete='SET NULL')),
        sa.Column('family_id', sa.UUID(), nullable=False),
        sa.Column('token_hash', sa.String(128), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('revoked_at', sa.DateTime(timezone=True)),
    )
    op.create_index('ix_sessions_user_active', 'sessions', ['user_id', 'revoked_at', 'expires_at'])
    op.create_index('ix_sessions_family', 'sessions', ['family_id'])
    op.create_table(
        'otp_challenges',
        sa.Column('id', sa.UUID(), primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('phone', sa.String(32), nullable=False),
        sa.Column('code_hash', sa.String(128), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('attempts', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('last_sent_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('verified_at', sa.DateTime(timezone=True)),
    )
    op.create_index('ix_otp_challenges_phone_active', 'otp_challenges', ['phone', 'expires_at'])


def downgrade() -> None:
    op.drop_index('ix_otp_challenges_phone_active', table_name='otp_challenges')
    op.drop_table('otp_challenges')
    op.drop_index('ix_sessions_family', table_name='sessions')
    op.drop_index('ix_sessions_user_active', table_name='sessions')
    op.drop_table('sessions')
