"""task_limits_and_proofs
Revision ID: 004_task_limits_and_proofs
Revises: 003_tasks_and_missions
Create Date: 2026-10-30 15:20:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '004_task_limits_and_proofs'
down_revision: Union[str, None] = '003_tasks_and_missions'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    
    # 1. Add new columns to tasks
    task_columns = [c['name'] for c in inspector.get_columns('tasks')]
    if 'action_type' not in task_columns:
        op.add_column('tasks', sa.Column('action_type', sa.String(length=32), server_default='account_follow', nullable=False))
    if 'sponsor_name' not in task_columns:
        op.add_column('tasks', sa.Column('sponsor_name', sa.String(length=128), nullable=True))
    if 'target_limit' not in task_columns:
        op.add_column('tasks', sa.Column('target_limit', sa.Integer(), server_default='0', nullable=False))
    if 'current_completions' not in task_columns:
        op.add_column('tasks', sa.Column('current_completions', sa.Integer(), server_default='0', nullable=False))
    if 'status' not in task_columns:
        op.add_column('tasks', sa.Column('status', sa.String(length=32), server_default='active', nullable=False))
        op.create_index(op.f('ix_tasks_status'), 'tasks', ['status'], unique=False)
    if 'is_auto_switch' not in task_columns:
        op.add_column('tasks', sa.Column('is_auto_switch', sa.Boolean(), server_default='false', nullable=False))
    if 'queue_order' not in task_columns:
        op.add_column('tasks', sa.Column('queue_order', sa.Integer(), server_default='0', nullable=False))
        op.create_index(op.f('ix_tasks_queue_order'), 'tasks', ['queue_order'], unique=False)

    # 2. Add new columns to user_tasks
    user_task_columns = [c['name'] for c in inspector.get_columns('user_tasks')]
    if 'order_index' not in user_task_columns:
        op.add_column('user_tasks', sa.Column('order_index', sa.Integer(), nullable=True))
        op.create_index(op.f('ix_user_tasks_order_index'), 'user_tasks', ['order_index'], unique=False)
    if 'local_screenshot_path' not in user_task_columns:
        op.add_column('user_tasks', sa.Column('local_screenshot_path', sa.String(length=500), nullable=True))


def downgrade() -> None:
    op.drop_column('user_tasks', 'local_screenshot_path')
    op.drop_index(op.f('ix_user_tasks_order_index'), table_name='user_tasks')
    op.drop_column('user_tasks', 'order_index')

    op.drop_index(op.f('ix_tasks_queue_order'), table_name='tasks')
    op.drop_column('tasks', 'queue_order')
    op.drop_column('tasks', 'is_auto_switch')
    op.drop_index(op.f('ix_tasks_status'), table_name='tasks')
    op.drop_column('tasks', 'status')
    op.drop_column('tasks', 'current_completions')
    op.drop_column('tasks', 'target_limit')
    op.drop_column('tasks', 'sponsor_name')
    op.drop_column('tasks', 'action_type')
