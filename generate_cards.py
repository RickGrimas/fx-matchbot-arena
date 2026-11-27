import os
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance

OUT_DIR = r"c:\Users\Smart Pc\Downloads\Loyihalar\Fx TDM matchbot\frontend\public\images\cards"
os.makedirs(OUT_DIR, exist_ok=True)

SOURCES = [
    r"C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792173406411_cb1e5a8e.png",
    r"C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792173418457_12ee0cab.png",
    r"C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792173432824_e20eced4.jpg",
    r"C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792173517582_4f8d61f4.png",
    r"C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792173590644_2e6bb981.png"
]

W, H = 720, 1020

def create_rich_cyber_bg(accent_rgb, secondary_rgb):
    bg = Image.new("RGBA", (W, H), (8, 14, 11, 255))
    draw = ImageDraw.Draw(bg)

    # Multi-stop volumetric radial halo behind upper body
    cx, cy = W // 2, int(H * 0.38)
    radius = int(W * 0.72)
    for r in range(radius, 0, -10):
        factor = 1.0 - (r / radius)
        glow_r = int(8 + (accent_rgb[0] * 0.28 * factor))
        glow_g = int(14 + (accent_rgb[1] * 0.28 * factor))
        glow_b = int(11 + (accent_rgb[2] * 0.28 * factor))
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(glow_r, glow_g, glow_b, 255))

    grid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    
    # Cyber perspective grid
    for x in range(0, W, 48):
        gd.line([(x, 0), (x, H)], fill=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 14), width=1)
    for y in range(0, H, 48):
        gd.line([(0, y), (W, y)], fill=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 14), width=1)

    # Concentric tactical circles
    for cr in [140, 220, 310]:
        gd.ellipse([cx - cr, cy - cr, cx + cr, cy + cr], outline=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 26), width=1)

    # Diagonal cyber laser streaks (outside center face zone)
    for lx in [60, 140, W - 140, W - 60]:
        gd.line([(lx, 0), (lx + 80, H)], fill=(secondary_rgb[0], secondary_rgb[1], secondary_rgb[2], 18), width=2)

    bg = Image.alpha_composite(bg, grid)
    return bg

def fit_character(src_path, card_idx):
    img = Image.open(src_path).convert("RGBA")
    sw, sh = img.size
    
    scale = max(W / sw, (H * 0.96) / sh)
    nw, nh = int(sw * scale), int(sh * scale)
    img_resized = img.resize((nw, nh), Image.Resampling.LANCZOS)
    
    char_canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ox = (W - nw) // 2
    
    # Specific vertical positioning to frame nicely
    if card_idx == 0:
        oy = int(H * 0.04) # Raven Valkyrie
    elif card_idx == 1:
        oy = int(H * 0.05) # Spiked Helm
    elif card_idx == 2:
        oy = int(H * 0.04) # Crimson Shinobi Booth
    elif card_idx == 3:
        oy = int(H * 0.07) # Platinum Cyber
    else:
        oy = int(H * 0.05) # Silver Shadow
        
    char_canvas.paste(img_resized, (ox, oy), img_resized)

    # Contrast & Clarity Grading
    rgb = char_canvas.convert("RGB")
    enh_c = ImageEnhance.Contrast(rgb).enhance(1.15)
    enh_s = ImageEnhance.Sharpness(enh_c).enhance(1.30)
    enh_col = ImageEnhance.Color(enh_s).enhance(1.10)
    
    graded = enh_col.convert("RGBA")
    graded.putalpha(char_canvas.split()[3])
    return graded

def apply_clean_gaming_hud(base_bg, char_layer, card_idx, accent_rgb, secondary_rgb):
    composite = Image.alpha_composite(base_bg, char_layer)
    hud = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(hud)

    # 1. Sleek Chamfered Gaming Border
    cut = 28
    outer_pts = [
        (cut, 16), (W - cut, 16), (W - 16, cut),
        (W - 16, H - cut), (W - cut, H - 16),
        (cut, H - 16), (16, H - cut), (16, cut)
    ]
    d.polygon(outer_pts, outline=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 220), width=3)
    
    inner_cut = 22
    inner_pts = [
        (inner_cut + 6, 24), (W - inner_cut - 6, 24), (W - 24, inner_cut + 6),
        (W - 24, H - inner_cut - 6), (W - inner_cut - 6, H - 24),
        (inner_cut + 6, H - 24), (24, H - inner_cut - 6), (24, inner_cut + 6)
    ]
    d.polygon(inner_pts, outline=(secondary_rgb[0], secondary_rgb[1], secondary_rgb[2], 100), width=1)

    # Heavy corner cyber brackets
    d.line([(38, 16), (80, 16)], fill=(255, 255, 255, 240), width=4)
    d.line([(16, 38), (16, 80)], fill=(255, 255, 255, 240), width=4)
    d.line([(W - 80, 16), (W - 38, 16)], fill=(255, 255, 255, 240), width=4)
    d.line([(W - 16, 38), (W - 16, 80)], fill=(255, 255, 255, 240), width=4)

    # Tactical Top Telemetry
    card_codes = ["FX-01", "FX-02", "FX-03", "FX-04", "FX-05"]
    class_tags = [
        "STANDARD // RAVEN VALKYRIE",
        "STANDARD // SPIKED HELMET REBEL",
        "STANDARD // CRIMSON SILENCE SHINOBI",
        "STANDARD // PLATINUM CYBER PHANTOM",
        "STANDARD // SILVER SHADOW VIPER"
    ]
    d.text((40, 30), f"{card_codes[card_idx]} // {class_tags[card_idx]}", fill=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 240))
    d.text((W - 130, 30), "SYS // READY", fill=(255, 255, 255, 180))

    # Flank Telemetry Notches (Left & Right margins, well away from face)
    for ny in [180, 240, 300, 360, 420, 480]:
        d.line([(24, ny), (34, ny)], fill=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 180), width=2)
        d.line([(W - 34, ny), (W - 24, ny)], fill=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 180), width=2)

    # Bespoke Flank & Corner Ornaments (Never on Face!)
    if card_idx == 0:
        # Card 1: Raven Valkyrie - Target reticle over the peace-sign hand ONLY (left-center, near x=230, y=520)
        px, py = 240, 520
        d.ellipse([px - 36, py - 36, px + 36, py + 36], outline=(74, 222, 128, 200), width=2)
        d.line([(px - 46, py), (px + 46, py)], fill=(74, 222, 128, 220), width=2)
        d.line([(px, py - 46), (px, py + 46)], fill=(74, 222, 128, 220), width=2)
        d.text((px - 32, py + 42), "AIM: PEACE", fill=(255, 255, 255, 200))
        # Outer cyber feathers in top-right and lower flanks
        for fx, fy in [(620, 180), (640, 260), (600, 340), (80, 680), (120, 740)]:
            d.polygon([(fx, fy), (fx + 18, fy - 26), (fx + 6, fy - 36)], fill=(255, 30, 86, 180))

    elif card_idx == 1:
        # Card 2: Spiked Helm - Golden aura above the helmet spikes (top zone, above y=220)
        # Glow above spikes
        d.line([(310, 230), (280, 150)], fill=(250, 204, 21, 230), width=3)
        d.line([(345, 230), (375, 150)], fill=(250, 204, 21, 230), width=3)
        d.arc([230, 110, 420, 260], start=200, end=340, fill=(250, 204, 21, 160), width=2)
        d.text((260, 120), "HELMET LV.3 // SPIKED AURA", fill=(250, 204, 21, 220))

    elif card_idx == 2:
        # Card 3: Crimson Shinobi - Shh Waveform to the right flank (x=500..600, y=360)
        wx, wy = 520, 360
        d.text((wx - 20, wy - 24), "0 dB // SHHH", fill=(245, 158, 11, 240))
        for i, h_bar in enumerate([8, 16, 28, 42, 22, 12, 34, 18]):
            bx = wx + (i * 10)
            d.line([(bx, wy - h_bar // 2), (bx, wy + h_bar // 2)], fill=(255, 30, 86, 210), width=3)
        # Horn accent above head
        d.arc([310, 60, 460, 180], start=190, end=350, fill=(255, 30, 86, 200), width=3)

    elif card_idx == 3:
        # Card 4: Platinum Cyber Phantom - Flanking Frost Diamonds & Corner Reticles (Outside Face)
        for dx, dy in [(90, 240), (90, 440), (W - 90, 240), (W - 90, 440)]:
            d.polygon([(dx, dy - 16), (dx + 12, dy), (dx, dy + 16), (dx - 12, dy)], fill=(56, 189, 248, 180), outline=(255, 255, 255, 240))
        # Top-left biometric status
        d.text((45, 75), "BIOMETRIC LOCK: 100%", fill=(56, 189, 248, 220))
        d.text((45, 95), "NEURAL SYNC // CRYO GAZE", fill=(74, 222, 128, 200))

    elif card_idx == 4:
        # Card 5: Silver Shadow Viper - Katana Slashes along outer shoulders (never across face!)
        # Left slash (from top-left to mid-left flank)
        d.line([(45, 220), (180, 520)], fill=(74, 222, 128, 200), width=4)
        d.line([(55, 220), (190, 520)], fill=(226, 232, 240, 240), width=2)
        # Right slash (from top-right to lower-right flank)
        d.line([(W - 45, 260), (W - 190, 600)], fill=(74, 222, 128, 200), width=4)
        d.line([(W - 55, 260), (W - 200, 600)], fill=(226, 232, 240, 240), width=2)
        d.text((W - 260, 75), "BLADE DANCE // VIPER", fill=(226, 232, 240, 220))

    # Bottom Gradient Vignette (so PubgCard3D's nameplate is 100% readable)
    bot_grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bg_draw = ImageDraw.Draw(bot_grad)
    for y in range(int(H * 0.70), H):
        alpha = int(255 * ((y - H * 0.70) / (H * 0.30)))
        bg_draw.line([(0, y), (W, y)], fill=(6, 12, 9, alpha), width=1)

    final = Image.alpha_composite(composite, hud)
    final = Image.alpha_composite(final, bot_grad)
    return final

PALETTES = [
    ((74, 222, 128), (255, 30, 86)),   # Card 1: Emerald + Crimson Raven
    ((74, 222, 128), (250, 204, 21)),  # Card 2: Emerald + Gold Spikes
    ((74, 222, 128), (245, 158, 11)),  # Card 3: Emerald + Gold Amber Shinobi
    ((74, 222, 128), (56, 189, 248)),  # Card 4: Emerald + Ice Cyan Platinum
    ((74, 222, 128), (226, 232, 240)), # Card 5: Emerald + Silver Shadow
]

for idx, src in enumerate(SOURCES):
    print(f"Generating Clean Ultra-Gaming Card #{idx + 1}...")
    accent_rgb, secondary_rgb = PALETTES[idx]
    base_bg = create_rich_cyber_bg(accent_rgb, secondary_rgb)
    char_layer = fit_character(src, idx)
    final_card = apply_clean_gaming_hud(base_bg, char_layer, idx, accent_rgb, secondary_rgb)
    
    out_file = os.path.join(OUT_DIR, f"card_0{idx + 1}.png")
    final_card.save(out_file, "PNG", quality=95)
    print(f"Saved: {out_file} ({final_card.size})")

print("ALL 5 CLEAN ULTRA-GAMING CARDS GENERATED!")
