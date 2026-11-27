"""remove_matchmaking_and_ratings
Revision ID: 005_remove_matchmaking_and_ratings
Revises: 004_task_limits_and_proofs
Create Date: 2026-11-17 14:00:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '005_remove_matchmaking_and_ratings'
down_revision: Union[str, None] = '004_task_limits_and_proofs'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    tables = inspector.get_table_names()

    # 1. Drop child tables first to respect foreign keys
    if 'rating_history' in tables:
        op.drop_table('rating_history')

    if 'season_leaderboard_snapshots' in tables:
        op.drop_table('season_leaderboard_snapshots')

    if 'matches' in tables:
        op.drop_table('matches')

    if 'seasons' in tables:
        op.drop_table('seasons')

    # 2. Safely drop columns from users using batch_alter_table for SQLite & Postgres compatibility
    if 'users' in tables:
        user_columns = [c['name'] for c in inspector.get_columns('users')]
        cols_to_remove = [
            'elo_rating', 'matches_played', 'wins', 'losses',
            'm416_elo', 'm416_matches', 'm416_wins', 'm416_losses',
            'm24_elo', 'm24_matches', 'm24_wins', 'm24_losses',
            'weekly_penalties_count', 'weekly_penalties_reset_at',
            'fps_last_changed_at'
        ]
        with op.batch_alter_table('users') as batch_op:
            for col in cols_to_remove:
                if col in user_columns:
                    batch_op.drop_column(col)


def downgrade() -> None:
    pass
