"""tasks_and_missions
Revision ID: 003_tasks_and_missions
Revises: 002_matchmaking_lifecycle
Create Date: 2026-10-29 21:15:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '003_tasks_and_missions'
down_revision: Union[str, None] = '002_matchmaking_lifecycle'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add bonus_spins to users table if not exists
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    user_columns = [c['name'] for c in inspector.get_columns('users')]
    if 'bonus_spins' not in user_columns:
        op.add_column('users', sa.Column('bonus_spins', sa.Integer(), server_default='0', nullable=False))

    # 2. Create tasks table if not exists
    tables = inspector.get_table_names()
    if 'tasks' not in tables:
        op.create_table(
            'tasks',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('title', sa.String(length=150), nullable=False),
            sa.Column('description', sa.String(length=500), nullable=True),
            sa.Column('task_type', sa.String(length=32), nullable=False),
            sa.Column('verification_method', sa.String(length=32), nullable=False),
            sa.Column('target_url', sa.String(length=500), nullable=False),
            sa.Column('target_identifier', sa.String(length=150), nullable=True),
            sa.Column('reward_coins', sa.Integer(), server_default='500', nullable=False),
            sa.Column('reward_spin_tickets', sa.Integer(), server_default='1', nullable=False),
            sa.Column('required_watch_seconds', sa.Integer(), server_default='30', nullable=False),
            sa.Column('timer_seconds', sa.Integer(), server_default='25', nullable=False),
            sa.Column('icon', sa.String(length=64), server_default='task_alt', nullable=False),
            sa.Column('badge_text', sa.String(length=64), nullable=True),
            sa.Column('is_active', sa.Boolean(), server_default='true', nullable=False),
            sa.Column('sort_order', sa.Integer(), server_default='0', nullable=False),
            sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
            sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
            sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_tasks_id'), 'tasks', ['id'], unique=False)
        op.create_index(op.f('ix_tasks_is_active'), 'tasks', ['is_active'], unique=False)
        op.create_index(op.f('ix_tasks_sort_order'), 'tasks', ['sort_order'], unique=False)
        op.create_index(op.f('ix_tasks_task_type'), 'tasks', ['task_type'], unique=False)

    # 3. Create user_tasks table if not exists
    if 'user_tasks' not in tables:
        op.create_table(
            'user_tasks',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('user_id', sa.Integer(), nullable=False),
            sa.Column('task_id', sa.Integer(), nullable=False),
            sa.Column('status', sa.String(length=32), server_default='pending', nullable=False),
            sa.Column('started_at', sa.DateTime(), nullable=True),
            sa.Column('completed_at', sa.DateTime(), nullable=True),
            sa.Column('screenshot_url', sa.String(), nullable=True),
            sa.Column('screenshot_hash', sa.String(length=64), nullable=True),
            sa.Column('ai_response_log', sa.Text(), nullable=True),
            sa.Column('attempts_count', sa.Integer(), server_default='0', nullable=False),
            sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
            sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(['task_id'], ['tasks.id'], ondelete='CASCADE'),
            sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
            sa.PrimaryKeyConstraint('id'),
            sa.UniqueConstraint('user_id', 'task_id', name='uq_user_task_pair')
        )
        op.create_index(op.f('ix_user_tasks_id'), 'user_tasks', ['id'], unique=False)
        op.create_index(op.f('ix_user_tasks_screenshot_hash'), 'user_tasks', ['screenshot_hash'], unique=False)
        op.create_index(op.f('ix_user_tasks_status'), 'user_tasks', ['status'], unique=False)
        op.create_index(op.f('ix_user_tasks_task_id'), 'user_tasks', ['task_id'], unique=False)
        op.create_index(op.f('ix_user_tasks_user_id'), 'user_tasks', ['user_id'], unique=False)


def downgrade() -> None:
    op.drop_table('user_tasks')
    op.drop_table('tasks')
    op.drop_column('users', 'bonus_spins')
