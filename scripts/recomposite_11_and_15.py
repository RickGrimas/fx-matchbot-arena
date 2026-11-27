import os
import sys

sys.path.append('scripts')
from generate_efootball_pubg_cards import composite_card

base_brain = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8"
cutouts_dir = "c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts"
dest_frontend = "c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/frontend/public/images/cards"

cards_11_15 = [
    {
        'id': 11,
        'name': 'NOIR TWINTAIL',
        'rating': 95,
        'sub': 'TACTICAL NOIR // VECTOR STRIKE',
        'code': 'FX-11',
        'cutout': os.path.join(cutouts_dir, 'cutout_11.png')
    },
    {
        'id': 15,
        'name': 'CRIMSON DEMON',
        'rating': 99,
        'sub': 'DRAGON M416 // HELLFIRE HUNT',
        'code': 'FX-15',
        'cutout': os.path.join(cutouts_dir, 'cutout_15.png')
    }
]

for c in cards_11_15:
    cid_str = str(c['id']).zfill(2)
    out_dest = os.path.join(dest_frontend, f"card_{cid_str}.png")
    out_brain = os.path.join(base_brain, f"card_{cid_str}.png")
    print(f"Compositing Card {c['id']} ({c['name']})...")
    res_card = composite_card(c, c['cutout'], out_dest)
    res_card.save(out_brain, "PNG")
    print(f"-> Saved: {out_dest} & {out_brain}")

print("\n=== Cards 11 and 15 successfully recomposited! ===")
