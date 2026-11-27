import os
import sys
from PIL import Image

sys.path.append("c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/scripts")
from generate_efootball_pubg_cards import composite_card, WIDTH, HEIGHT

base_brain = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8"
cutouts_dir = "c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts"
dest_frontend = "c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/frontend/public/images/cards"

# Card 2
c2 = {
    'id': 2,
    'name': 'SPIKED VANGUARD',
    'rating': 96,
    'sub': 'HEAVY ASSAULT // GOLDEN HORN',
    'code': 'FX-02',
    'cutout': os.path.join(cutouts_dir, 'cutout_02.png')
}
out2_front = os.path.join(dest_frontend, "card_02.png")
out2_brain = os.path.join(base_brain, "card_02.png")
card2 = composite_card(c2, c2['cutout'], out2_front)
card2.save(out2_brain, "PNG")

# Card 3
c3 = {
    'id': 3,
    'name': 'CRIMSON SHINOBI',
    'rating': 97,
    'sub': 'STEALTH ASSASSIN // SILENT KILL',
    'code': 'FX-03',
    'cutout': os.path.join(cutouts_dir, 'cutout_03.png')
}
out3_front = os.path.join(dest_frontend, "card_03.png")
out3_brain = os.path.join(base_brain, "card_03.png")
card3 = composite_card(c3, c3['cutout'], out3_front)
card3.save(out3_brain, "PNG")

print("Both cards regenerated and saved!")
