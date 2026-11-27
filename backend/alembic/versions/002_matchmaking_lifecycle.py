"""matchmaking_lifecycle
Revision ID: 002_matchmaking_lifecycle
Revises: 001_initial_schema
Create Date: 2026-09-08 14:45:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '002_matchmaking_lifecycle'
down_revision: Union[str, None] = '001_initial_schema'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add new columns to matches table
    op.add_column('matches', sa.Column('host_screenshot_url', sa.String(length=512), nullable=True))
    op.add_column('matches', sa.Column('guest_screenshot_url', sa.String(length=512), nullable=True))
    op.add_column('matches', sa.Column('dispute_reason', sa.String(length=512), nullable=True))
    op.add_column('matches', sa.Column('is_afk_reported', sa.Boolean(), server_default='false', nullable=False))
    op.add_column('matches', sa.Column('afk_reported_by_id', sa.Integer(), nullable=True))
    op.add_column('matches', sa.Column('expires_at', sa.DateTime(), nullable=True))
    
    op.create_foreign_key('fk_matches_afk_reported_by_id', 'matches', 'users', ['afk_reported_by_id'], ['id'])
    op.create_index(op.f('ix_matches_expires_at'), 'matches', ['expires_at'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_matches_expires_at'), table_name='matches')
    op.drop_constraint('fk_matches_afk_reported_by_id', 'matches', type_='foreignkey')
    op.drop_column('matches', 'expires_at')
    op.drop_column('matches', 'afk_reported_by_id')
    op.drop_column('matches', 'is_afk_reported')
    op.drop_column('matches', 'dispute_reason')
    op.drop_column('matches', 'guest_screenshot_url')
    op.drop_column('matches', 'host_screenshot_url')
