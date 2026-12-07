"""add fair weekly highlights ranking

Revision ID: 0021_highlights_ranking
Revises: 0020_marketing_campaigns
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '0021_highlights_ranking'
down_revision: Union[str, None] = '0020_marketing_campaigns'
branch_labels: Union[str, None] = None
depends_on: Union[str, None] = None


def upgrade() -> None:
    op.create_table(
        'hall_of_fame',
        sa.Column('id', sa.UUID(), primary_key=True, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('category_id', sa.UUID(), sa.ForeignKey('category_taxonomy.id', ondelete='CASCADE'), nullable=False),
        sa.Column('city', sa.String(100), nullable=False),
        sa.Column('entity_type', sa.String(20), nullable=False),
        sa.Column('entity_id', sa.UUID(), nullable=False),
        sa.Column('wins', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('last_week_start', sa.DateTime(timezone=True), nullable=False),
        sa.Column('best_score', sa.Numeric(12, 4), nullable=False),
        sa.UniqueConstraint('category_id', 'city', 'entity_type', 'entity_id', name='uq_hall_of_fame_entity'),
    )
    op.execute("""
        INSERT INTO category_taxonomy (id, created_at, updated_at, slug, label_ro, label_en, sort_order, active)
        VALUES
          (gen_random_uuid(), now(), now(), 'barber', 'Frizerie', 'Barber', 1, true),
          (gen_random_uuid(), now(), now(), 'hair', 'Coafura', 'Hair', 2, true),
          (gen_random_uuid(), now(), now(), 'nails', 'Unghii', 'Nails', 3, true),
          (gen_random_uuid(), now(), now(), 'beauty', 'Infrumusetare', 'Beauty', 4, true),
          (gen_random_uuid(), now(), now(), 'spa', 'Spa', 'Spa', 5, true)
        ON CONFLICT (slug) DO NOTHING
    """)
    op.execute("""
        INSERT INTO business_categories (id, created_at, updated_at, business_id, category_id, verified)
        SELECT gen_random_uuid(), now(), now(), b.id, c.id, false
        FROM businesses b
        CROSS JOIN category_taxonomy c
        WHERE c.slug = 'barber' AND b.is_published = true AND b.deleted_at IS NULL
          AND NOT EXISTS (
            SELECT 1 FROM business_categories bc WHERE bc.business_id = b.id
          )
    """)


def downgrade() -> None:
    op.drop_table('hall_of_fame')
