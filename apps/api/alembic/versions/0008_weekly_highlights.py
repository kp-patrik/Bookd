"""add category taxonomy and weekly highlights

Revision ID: 0008_weekly_highlights
Revises: 0007_search_indexes
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '0008_weekly_highlights'
down_revision: Union[str, None] = '0007_search_indexes'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute('CREATE EXTENSION IF NOT EXISTS pgcrypto')
    op.create_table('category_taxonomy',
        sa.Column('id', sa.UUID(), primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('slug', sa.String(80), nullable=False, unique=True),
        sa.Column('label_ro', sa.String(180), nullable=False),
        sa.Column('label_en', sa.String(180), nullable=False),
        sa.Column('sort_order', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('active', sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_table('business_categories',
        sa.Column('id', sa.UUID(), primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('business_id', sa.UUID(), sa.ForeignKey('businesses.id', ondelete='CASCADE'), nullable=False),
        sa.Column('category_id', sa.UUID(), sa.ForeignKey('category_taxonomy.id', ondelete='CASCADE'), nullable=False),
        sa.Column('verified', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.UniqueConstraint('business_id', 'category_id', name='uq_business_category'),
    )
    op.create_table('weekly_highlights',
        sa.Column('id', sa.UUID(), primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('category_id', sa.UUID(), sa.ForeignKey('category_taxonomy.id', ondelete='CASCADE'), nullable=False),
        sa.Column('city', sa.String(100), nullable=False),
        sa.Column('week_start', sa.DateTime(timezone=True), nullable=False),
        sa.Column('entity_type', sa.String(20), nullable=False),
        sa.Column('entity_id', sa.UUID(), nullable=False),
        sa.Column('score', sa.Numeric(12, 4), nullable=False),
        sa.Column('rank', sa.Integer(), nullable=False),
        sa.Column('badge', sa.String(32), nullable=False, server_default='winner'),
        sa.Column('score_breakdown', sa.JSON(), nullable=False, server_default='{}'),
        sa.UniqueConstraint('category_id', 'city', 'week_start', 'entity_type', 'entity_id', name='uq_weekly_highlight_entity'),
    )
    op.create_index('ix_weekly_highlights_lookup', 'weekly_highlights', ['category_id', 'city', 'week_start', 'rank'])
    categories = [
        ('hair-styling', 'Coafor și hairstyling', 'Hair salon and styling'), ('barber', 'Frizerie și barber shop', 'Barber shop'),
        ('nails', 'Unghii cu gel - Nails', 'Gel nails'), ('cosmetics', 'Cosmetică', 'Cosmetics and skincare'),
        ('brows', 'Laminare și stilizare sprâncene', 'Brow lamination and styling'), ('laser-hair-removal', 'Epilare definitivă', 'Permanent hair removal'),
        ('body-treatments', 'Tratamente și remodelare corporală', 'Body treatments and contouring'), ('medical-aesthetics', 'Estetică medicală și injectabile', 'Medical aesthetics and injectables'),
        ('massage', 'Masaj', 'Massage'), ('micropigmentation', 'Micropigmentare', 'Micropigmentation'), ('lashes', 'Extensii gene - Lashes', 'Lash extensions'),
        ('makeup', 'Makeup', 'Makeup'), ('other', 'Alte servicii', 'Other services'),
    ]
    taxonomy = sa.table('category_taxonomy', sa.column('id', sa.UUID()), sa.column('slug', sa.String()), sa.column('label_ro', sa.String()), sa.column('label_en', sa.String()), sa.column('sort_order', sa.Integer()))
    for index, (slug, label_ro, label_en) in enumerate(categories):
        op.execute(sa.insert(taxonomy).values(id=sa.text('gen_random_uuid()'), slug=slug, label_ro=label_ro, label_en=label_en, sort_order=index))


def downgrade() -> None:
    op.drop_index('ix_weekly_highlights_lookup', table_name='weekly_highlights')
    op.drop_table('weekly_highlights')
    op.drop_table('business_categories')
    op.drop_table('category_taxonomy')
