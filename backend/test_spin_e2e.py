import urllib.request
import json

BASE = "http://127.0.0.1:8000/api/v1"

def req(url, data=None, token=None, method=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    bdata = json.dumps(data).encode() if data is not None else None
    r = urllib.request.Request(url, data=bdata, headers=headers, method=method)
    with urllib.request.urlopen(r) as resp:
        return json.loads(resp.read().decode())

def main():
    print("1. Testing Public Wheel Endpoint...")
    wheel = req(f"{BASE}/spin/config")
    assert wheel["success"] is True
    assert len(wheel["sectors"]) == 15
    print("  [PASS] Public wheel returned 15 active sectors, countdown:", wheel["countdown"])

    print("2. Testing Super Admin Auth...")
    login = req(f"{BASE}/admin/auth/login", {"telegram_id": 123456789, "password": "admin123"})
    token = login["access_token"]
    print("  [PASS] Super Admin logged in successfully.")

    print("3. Testing 00:00 Rotation Telemetry...")
    rot_status = req(f"{BASE}/admin/spin/rotation-status", token=token)
    assert rot_status["sectors_count"] == 15
    print("  [PASS] Next rotation in:", rot_status["next_rotation_formatted"], f"({rot_status['next_rotation_human']})")

    print("4. Testing Master Catalog List...")
    catalog = req(f"{BASE}/admin/spin/catalog", token=token)
    assert len(catalog) >= 15
    print(f"  [PASS] Catalog contains {len(catalog)} prizes.")

    print("5. Testing Adding New Prize to Master Catalog...")
    new_prize = req(f"{BASE}/admin/spin/catalog", {
        "title": "Test Glacier AWM Skin",
        "reward_type": "item",
        "amount": 1.0,
        "icon_name": "gift",
        "color_hex": "#38bdf8",
        "is_active": True
    }, token=token)
    new_id = new_prize["id"]
    print(f"  [PASS] Created prize #{new_id}: {new_prize['title']}")

    print("6. Testing Updating Prize in Catalog...")
    updated_prize = req(f"{BASE}/admin/spin/catalog/{new_id}", {
        "title": "Glacier AWM Legend (Upgraded)",
        "amount": 2.0
    }, token=token, method="PUT")
    assert updated_prize["amount"] == 2.0
    print(f"  [PASS] Updated prize #{new_id}: {updated_prize['title']}")

    print("7. Testing Direct Live Sector Edit (Sector #1)...")
    sec_update = req(f"{BASE}/admin/spin/sector/1", {
        "title": "60 UC Maxsus Bonus",
        "reward_type": "uc",
        "amount": 60.0,
        "fake_percentage": 2.0
    }, token=token, method="PUT")
    assert sec_update["status"] == "success"
    print("  [PASS] Sector #1 updated directly.")

    print("8. Verifying Public Wheel Reflects Sector #1 Edit...")
    wheel_check = req(f"{BASE}/spin/config")
    assert wheel_check["sectors"][0]["title"] == "60 UC Maxsus Bonus"
    print("  [PASS] Public wheel immediately updated with edited sector!")

    print("9. Testing Daily/Manual Wheel Rotation from Catalog...")
    rot_result = req(f"{BASE}/admin/spin/rotate-daily-wheel", token=token, method="POST")
    assert rot_result["status"] == "success"
    print("  [PASS] 15 wheel sectors repopulated from master catalog.")

    print("10. Cleaning up Test Prize from Catalog...")
    del_result = req(f"{BASE}/admin/spin/catalog/{new_id}", token=token, method="DELETE")
    assert del_result["status"] == "success"
    print(f"  [PASS] Test prize #{new_id} cleaned up.")

    # Restore Sector #1 title
    req(f"{BASE}/admin/spin/sector/1", {"title": "60 UC Vauchyer", "amount": 60.0, "fake_percentage": 1.5}, token=token, method="PUT")
    print("=== ALL 10 E2E TESTS PASSED 100%! ===")

if __name__ == "__main__":
    main()
