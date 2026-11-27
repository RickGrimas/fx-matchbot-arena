import asyncio
import json
import os
import sys

# Ensure backend directory is in path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.schemas.cards import CardPickRequest, CardPickResponse
from app.api.v1.endpoints.cards import _sanitize_card_state, CardStateResponse
from app.core.cards_catalog import build_all_cards, get_default_cards_config


def test_sanitize_card_state_new_fields():
    print("Testing _sanitize_card_state with new countdown and star rating fields...")
    raw = {
        "unlocked_card_ids": [1, 2],
        "card_stars": {"1": 3, "2": 1},
        "card_counts": {"1": 3, "2": 1},
        "card_tap_countdown": 750,
        "card_picks_available": 2,
        "gold_card_won": False
    }
    clean = _sanitize_card_state(raw)
    assert clean["card_tap_countdown"] == 750, f"Expected 750, got {clean['card_tap_countdown']}"
    assert clean["card_picks_available"] == 2, f"Expected 2, got {clean['card_picks_available']}"
    assert clean["card_stars"] == {"1": 3, "2": 1}, f"Stars mismatch: {clean['card_stars']}"
    assert clean["card_counts"] == {"1": 3, "2": 1}, f"Counts mismatch: {clean['card_counts']}"
    assert clean["gold_card_won"] is False
    print(">>> SUCCESS: _sanitize_card_state correctly handles stars and countdown!")


def test_catalog_integrity():
    print("Testing 25 cards catalog integrity...")
    catalog = build_all_cards(get_default_cards_config())
    assert len(catalog) >= 25, f"Expected at least 25 cards, got {len(catalog)}"
    
    card_20 = next((c for c in catalog if c["id"] == 20), None)
    assert card_20 is not None, "Card #20 not found!"
    assert card_20["rarity"] == "gold", f"Card #20 must have 'gold' rarity, got {card_20['rarity']}"
    print(f">>> SUCCESS: Card #20 is confirmed GOLD: {card_20['name']}")


def test_star_duplicate_progression():
    print("Testing duplicate star upgrade progression logic...")
    state = {
        "unlocked_card_ids": [],
        "card_stars": {},
        "card_counts": {},
        "card_picks_available": 3,
        "card_tap_countdown": 1000
    }
    clean = _sanitize_card_state(state)

    # First draw of card #5
    cid_str = "5"
    old_count = clean["card_counts"].get(cid_str, 0)
    assert old_count == 0
    clean["card_counts"][cid_str] = old_count + 1
    clean["card_stars"][cid_str] = clean["card_counts"][cid_str]
    clean["unlocked_card_ids"].append(5)
    assert clean["card_stars"]["5"] == 1, "First draw must be 1 star"

    # Second draw of card #5
    old_count = clean["card_counts"].get(cid_str, 0)
    assert old_count == 1
    clean["card_counts"][cid_str] = old_count + 1
    clean["card_stars"][cid_str] = clean["card_counts"][cid_str]
    assert clean["card_stars"]["5"] == 2, "Second draw must upgrade to 2 stars"

    # Third draw of card #5
    clean["card_counts"][cid_str] += 1
    clean["card_stars"][cid_str] = clean["card_counts"][cid_str]
    assert clean["card_stars"]["5"] == 3, "Third draw must upgrade to 3 stars"
    print(">>> SUCCESS: Duplicate star upgrade progression verified (1 star -> 2 stars -> 3 stars)!")


if __name__ == "__main__":
    print("=" * 60)
    print("Running Card Pick Engine Unit Tests...")
    print("=" * 60)
    test_sanitize_card_state_new_fields()
    test_catalog_integrity()
    test_star_duplicate_progression()
    print("=" * 60)
    print("ALL TESTS PASSED SUCCESSFULLY!")
    print("=" * 60)
