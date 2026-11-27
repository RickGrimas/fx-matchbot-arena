import sqlite3

def migrate_sqlite():
    conn = sqlite3.connect('local_fxtdm.db')
    c = conn.cursor()

    c.execute('PRAGMA table_info(tasks)')
    cols = [r[1] for r in c.fetchall()]

    new_task_cols = [
        ('action_type', "ALTER TABLE tasks ADD COLUMN action_type VARCHAR(32) DEFAULT 'account_follow'"),
        ('sponsor_name', "ALTER TABLE tasks ADD COLUMN sponsor_name VARCHAR(128)"),
        ('target_limit', "ALTER TABLE tasks ADD COLUMN target_limit INTEGER DEFAULT 0"),
        ('current_completions', "ALTER TABLE tasks ADD COLUMN current_completions INTEGER DEFAULT 0"),
        ('status', "ALTER TABLE tasks ADD COLUMN status VARCHAR(32) DEFAULT 'active'"),
        ('is_auto_switch', "ALTER TABLE tasks ADD COLUMN is_auto_switch BOOLEAN DEFAULT 0"),
        ('queue_order', "ALTER TABLE tasks ADD COLUMN queue_order INTEGER DEFAULT 0"),
    ]

    for col, sql in new_task_cols:
        if col not in cols:
            print(f"Adding {col} to tasks table...")
            c.execute(sql)

    c.execute('PRAGMA table_info(user_tasks)')
    ucols = [r[1] for r in c.fetchall()]

    new_user_task_cols = [
        ('order_index', "ALTER TABLE user_tasks ADD COLUMN order_index INTEGER"),
        ('local_screenshot_path', "ALTER TABLE user_tasks ADD COLUMN local_screenshot_path VARCHAR(500)"),
    ]

    for col, sql in new_user_task_cols:
        if col not in ucols:
            print(f"Adding {col} to user_tasks table...")
            c.execute(sql)

    c.execute('PRAGMA table_info(users)')
    user_cols = [r[1] for r in c.fetchall()]
    if 'bonus_spins' not in user_cols:
        print("Adding bonus_spins to users table...")
        c.execute("ALTER TABLE users ADD COLUMN bonus_spins INTEGER DEFAULT 0 NOT NULL")

    conn.commit()
    conn.close()
    print("SQLite migration completed successfully!")

if __name__ == '__main__':
    migrate_sqlite()
