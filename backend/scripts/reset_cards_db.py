import sqlite3
import os

db_path = "backend/local_fxtdm.db"
if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    c.execute("SELECT key, value_json FROM system_settings WHERE key LIKE 'user_cards_%'")
    rows = c.fetchall()
    print(f"Found {len(rows)} user_cards rows:")
    for r in rows:
        print("  Key:", r[0], "Value:", r[1][:100])
    
    # Clean/Reset all user_cards to empty state
    empty_state_json = '{"unlocked_card_ids": [], "unlocked_card_levels": {}, "card_stars": {}, "card_counts": {}, "card_tap_countdown": 1000, "card_picks_available": 0, "gold_card_won": false, "active_card_id": null, "active_card_taps": 0, "current_level": 1}'
    c.execute("UPDATE system_settings SET value_json = ? WHERE key LIKE 'user_cards_%'", (empty_state_json,))
    conn.commit()
    print("All user_cards rows in local_fxtdm.db have been reset to empty state!")
else:
    print(f"Database {db_path} not found.")
