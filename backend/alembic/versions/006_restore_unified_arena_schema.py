"""restore_unified_arena_schema

Revision ID: 006_restore_unified_arena_schema
Revises: 005_remove_matchmaking_and_ratings
Create Date: 2026-11-27 15:20:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '006_restore_unified_arena_schema'
down_revision: Union[str, None] = '005_remove_matchmaking_and_ratings'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    tables = inspector.get_table_names()

    # 1. Restore columns to users table if missing
    if 'users' in tables:
        user_columns = [c['name'] for c in inspector.get_columns('users')]
        with op.batch_alter_table('users') as batch_op:
            if 'elo_rating' not in user_columns:
                batch_op.add_column(sa.Column('elo_rating', sa.Float(), nullable=False, server_default='0.0'))
            if 'matches_played' not in user_columns:
                batch_op.add_column(sa.Column('matches_played', sa.Integer(), nullable=False, server_default='0'))
            if 'wins' not in user_columns:
                batch_op.add_column(sa.Column('wins', sa.Integer(), nullable=False, server_default='0'))
            if 'losses' not in user_columns:
                batch_op.add_column(sa.Column('losses', sa.Integer(), nullable=False, server_default='0'))
            if 'm416_elo' not in user_columns:
                batch_op.add_column(sa.Column('m416_elo', sa.Float(), nullable=False, server_default='0.0'))
            if 'm416_matches' not in user_columns:
                batch_op.add_column(sa.Column('m416_matches', sa.Integer(), nullable=False, server_default='0'))
            if 'm416_wins' not in user_columns:
                batch_op.add_column(sa.Column('m416_wins', sa.Integer(), nullable=False, server_default='0'))
            if 'm416_losses' not in user_columns:
                batch_op.add_column(sa.Column('m416_losses', sa.Integer(), nullable=False, server_default='0'))
            if 'm24_elo' not in user_columns:
                batch_op.add_column(sa.Column('m24_elo', sa.Float(), nullable=False, server_default='0.0'))
            if 'm24_matches' not in user_columns:
                batch_op.add_column(sa.Column('m24_matches', sa.Integer(), nullable=False, server_default='0'))
            if 'm24_wins' not in user_columns:
                batch_op.add_column(sa.Column('m24_wins', sa.Integer(), nullable=False, server_default='0'))
            if 'm24_losses' not in user_columns:
                batch_op.add_column(sa.Column('m24_losses', sa.Integer(), nullable=False, server_default='0'))
            if 'weekly_penalties_count' not in user_columns:
                batch_op.add_column(sa.Column('weekly_penalties_count', sa.Integer(), nullable=False, server_default='0'))
            if 'weekly_penalties_reset_at' not in user_columns:
                batch_op.add_column(sa.Column('weekly_penalties_reset_at', sa.DateTime(), nullable=True))
            if 'fps_last_changed_at' not in user_columns:
                batch_op.add_column(sa.Column('fps_last_changed_at', sa.DateTime(), nullable=True))

    # 2. Re-create matches table if not exists
    if 'matches' not in tables:
        op.create_table(
            'matches',
            sa.Column('id', sa.Integer(), primary_key=True, index=True),
            sa.Column('host_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
            sa.Column('guest_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=True),
            sa.Column('status', sa.String(length=32), server_default='queued', index=True),
            sa.Column('weapon', sa.String(length=16), server_default='M416', nullable=False),
            sa.Column('host_score', sa.Integer(), nullable=True),
            sa.Column('guest_score', sa.Integer(), nullable=True),
            sa.Column('winner_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=True),
            sa.Column('room_code', sa.String(length=32), nullable=True),
            sa.Column('verifier_code', sa.String(length=8), nullable=True),
            sa.Column('screenshot_url', sa.String(length=512), nullable=True),
            sa.Column('host_screenshot_url', sa.String(length=512), nullable=True),
            sa.Column('guest_screenshot_url', sa.String(length=512), nullable=True),
            sa.Column('screenshot_hash', sa.String(length=64), nullable=True, index=True),
            sa.Column('ai_verified', sa.Boolean(), server_default='false', nullable=False),
            sa.Column('ai_confidence', sa.String(length=32), nullable=True),
            sa.Column('dispute_reason', sa.String(length=512), nullable=True),
            sa.Column('is_afk_reported', sa.Boolean(), server_default='false', nullable=False),
            sa.Column('afk_reported_by_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=True),
            sa.Column('expires_at', sa.DateTime(), nullable=True, index=True),
            sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
            sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        )

    # 3. Re-create rating_history table if not exists
    if 'rating_history' not in tables:
        op.create_table(
            'rating_history',
            sa.Column('id', sa.Integer(), primary_key=True, index=True),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True),
            sa.Column('elo_before', sa.Float(), nullable=False),
            sa.Column('elo_after', sa.Float(), nullable=False),
            sa.Column('elo_change', sa.Float(), nullable=False),
            sa.Column('match_id', sa.Integer(), sa.ForeignKey('matches.id', ondelete='SET NULL'), nullable=True, index=True),
            sa.Column('reason', sa.String(length=64), server_default='match_result', nullable=False),
            sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), index=True, nullable=False),
        )


def downgrade() -> None:
    pass
