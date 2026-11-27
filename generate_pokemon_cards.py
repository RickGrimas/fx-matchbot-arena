import os
import math
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

OUT_DIR = r"c:\Users\Smart Pc\Downloads\Loyihalar\Fx TDM matchbot\frontend\public\images\cards"
os.makedirs(OUT_DIR, exist_ok=True)

SOURCES = [
    r"C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792173406411_cb1e5a8e.png",
    r"C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792173418457_12ee0cab.png",
    r"C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792173432824_e20eced4.jpg",
    r"C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792173517582_4f8d61f4.png",
    r"C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792173590644_2e6bb981.png"
]

W, H = 800, 1120

def get_font(name, size):
    try:
        p = os.path.join(r"C:\Windows\Fonts", name)
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    except:
        pass
    return ImageFont.load_default()

font_title = get_font("bahnschrift.ttf", 32)
font_bold_lg = get_font("segoeuib.ttf", 26)
font_roman = get_font("impact.ttf", 36)
font_dmg = get_font("impact.ttf", 36)
font_body = get_font("segoeuib.ttf", 18)
font_desc = get_font("segoeui.ttf", 15)
font_sub = get_font("consolab.ttf", 14)
font_tiny = get_font("consolab.ttf", 11)

CARD_DATA = [
    {
        "id": "FX-01",
        "num": "01/25",
        "name": "RAVEN VALKYRIE",
        "class": "TACTICAL OPERATIVE // ASSAULT",
        "hp": "130 HP",
        "element": "ASSAULT",
        "info": "HT: 1.74M • WT: 58KG • SQUAD SPECIALIST",
        "move1_cost": "[5.56] [5.56]",
        "move1_name": "M416 CLAW BURST",
        "move1_dmg": "70",
        "move1_desc": "Fires a 5-round high-velocity burst with zero recoil climb. Deals +20 bonus damage on headshot.",
        "move2_cost": "[ULT] [5.56]",
        "move2_name": "RAVEN SHADOW DIVE",
        "move2_dmg": "120",
        "move2_desc": "Deploys tactical dark feathers into combat stealth, executing an unblockable armor-piercing strike.",
        "weak": "SNIPER x2",
        "res": "SMG -20",
        "retreat": "1 COIN",
        "accent": (34, 197, 94),
        "crop_focus": 0.40
    },
    {
        "id": "FX-02",
        "num": "02/25",
        "name": "SPIKED VANGUARD",
        "class": "TACTICAL OPERATIVE // HEAVY ASSAULT",
        "hp": "140 HP",
        "element": "HEAVY",
        "info": "HT: 1.70M • WT: 55KG • BIKER REBEL",
        "move1_cost": "[7.62] [7.62]",
        "move1_name": "BERYL M762 BREAKER",
        "move1_dmg": "80",
        "move1_desc": "Heavy 7.62mm kinetic barrage that shatters enemy level-2 body shields on direct impact.",
        "move2_cost": "[ULT] [7.62]",
        "move2_name": "GOLD HORN OVERDRIVE",
        "move2_dmg": "130",
        "move2_desc": "Activates spiked skull helmet combat booster, granting 40% ballistic damage resistance.",
        "weak": "MELEE x2",
        "res": "EXPLOSIVE -30",
        "retreat": "2 COINS",
        "accent": (250, 204, 21),
        "crop_focus": 0.38
    },
    {
        "id": "FX-03",
        "num": "03/25",
        "name": "CRIMSON SHINOBI",
        "class": "TACTICAL OPERATIVE // INFILTRATOR",
        "hp": "120 HP",
        "element": "STEALTH",
        "info": "HT: 1.68M • WT: 52KG • STEALTH ASSASSIN",
        "move1_cost": "[.45] [.45]",
        "move1_name": "VECTOR SILENT SPRAY",
        "move1_dmg": "65",
        "move1_desc": "Suppressed submachine gun rapid burst producing 0 dB sound signature on tactical minimaps.",
        "move2_cost": "[ULT] [.45]",
        "move2_name": "0 dB // SILENCE PROTOCOL",
        "move2_dmg": "115",
        "move2_desc": "Silences all battlefield audio for 5 seconds, delivering a devastating backstab finisher.",
        "weak": "SHOTGUN x2",
        "res": "RECON -25",
        "retreat": "1 COIN",
        "accent": (245, 158, 11),
        "crop_focus": 0.36
    },
    {
        "id": "FX-04",
        "num": "04/25",
        "name": "PLATINUM PHANTOM",
        "class": "TACTICAL OPERATIVE // NEURAL SNIPER",
        "hp": "125 HP",
        "element": "SNIPER",
        "info": "HT: 1.76M • WT: 59KG • CYBER MARKSMAN",
        "move1_cost": "[.300] [.300]",
        "move1_name": "AWM CRYO SLUG",
        "move1_dmg": "90",
        "move1_desc": "Extreme-range magnum shot with sub-zero cryo propellant that slows enemy movement speed by 50%.",
        "move2_cost": "[ULT] [.300]",
        "move2_name": "NEURAL LOCK MATRIX",
        "move2_dmg": "140",
        "move2_desc": "Biometric face-scanner calculates trajectory with 99.8% precision for an instant elimination.",
        "weak": "SMG x2",
        "res": "COLD -40",
        "retreat": "1 COIN",
        "accent": (56, 189, 248),
        "crop_focus": 0.35
    },
    {
        "id": "FX-05",
        "num": "05/25",
        "name": "SHADOW VIPER",
        "class": "TACTICAL OPERATIVE // BLADE MASTER",
        "hp": "135 HP",
        "element": "DUELIST",
        "info": "HT: 1.71M • WT: 54KG • SHADOW DUELIST",
        "move1_cost": "[5.7] [5.7]",
        "move1_name": "P90 VIPER DANCE",
        "move1_dmg": "75",
        "move1_desc": "High-capacity 50-round circular drum spray unleashed while performing a fluid evasive dash.",
        "move2_cost": "[ULT] [BLADE]",
        "move2_name": "SILVER KATANA SLASH",
        "move2_dmg": "125",
        "move2_desc": "Draws an ultra-sharp silver katana in a blinding arc, severing all defensive fortifications.",
        "weak": "ASSAULT x2",
        "res": "PIERCING -30",
        "retreat": "1 COIN",
        "accent": (226, 232, 240),
        "crop_focus": 0.38
    }
]

def draw_wrapped_text(draw, text, x, y, max_w, font, fill, line_height=20):
    words = text.split()
    lines = []
    current_line = []
    for word in words:
        test_line = " ".join(current_line + [word])
        bbox = draw.textbbox((0, 0), test_line, font=font)
        w = bbox[2] - bbox[0]
        if w <= max_w:
            current_line.append(word)
        else:
            if current_line:
                lines.append(" ".join(current_line))
            current_line = [word]
    if current_line:
        lines.append(" ".join(current_line))
    for i, line in enumerate(lines):
        draw.text((x, y + i * line_height), line, font=font, fill=fill)

def render_pokemon_pubg_card(src_path, data, idx):
    # 1. Base card stock: Dark titanium / carbon background
    card = Image.new("RGBA", (W, H), (15, 20, 24, 255))
    draw = ImageDraw.Draw(card)

    # Subtle carbon grid texture
    grid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    for x in range(0, W, 10):
        gd.line([(x, 0), (x, H)], fill=(255, 255, 255, 3), width=1)
    for y in range(0, H, 10):
        gd.line([(0, y), (W, y)], fill=(255, 255, 255, 3), width=1)
    card = Image.alpha_composite(card, grid)
    draw = ImageDraw.Draw(card)

    # Outer Card Border (chamfered gaming edges)
    # Emerald outer border (Standart Tier)
    em_color = (34, 197, 94, 255)
    border_cut = 32
    outer_poly = [
        (border_cut, 12), (W - border_cut, 12), (W - 12, border_cut),
        (W - 12, H - border_cut), (W - border_cut, H - 12),
        (border_cut, H - 12), (12, H - border_cut), (12, border_cut)
    ]
    draw.polygon(outer_poly, outline=em_color, width=4)

    # Secondary inner metallic hairline
    inner_poly = [
        (border_cut + 6, 20), (W - border_cut - 6, 20), (W - 20, border_cut + 6),
        (W - 20, H - border_cut - 6), (W - border_cut - 6, H - 20),
        (border_cut + 6, H - 20), (20, H - border_cut - 6), (20, border_cut + 6)
    ]
    draw.polygon(inner_poly, outline=(65, 80, 95, 180), width=1)

    # Corner brackets in pure silver-white
    for bx, by in [(35, 12), (W - 75, 12), (35, H - 15), (W - 75, H - 15)]:
        draw.line([(bx, by), (bx + 40, by)], fill=(255, 255, 255, 220), width=4)

    # ==================== TOP HEADER SECTION ====================
    # Header bar background
    header_poly = [
        (32, 28), (W - 32, 28), (W - 28, 92), (28, 92)
    ]
    draw.polygon(header_poly, fill=(22, 30, 38, 240))
    draw.line([(32, 92), (W - 32, 92)], fill=em_color, width=2)

    # ROMAN NUMERAL "I" CREST (Left Header Badge)
    badge_cx, badge_cy = 66, 60
    badge_r = 25
    badge_pts = [
        (badge_cx, badge_cy - badge_r),
        (badge_cx + int(badge_r * 0.866), badge_cy - int(badge_r * 0.5)),
        (badge_cx + int(badge_r * 0.866), badge_cy + int(badge_r * 0.5)),
        (badge_cx, badge_cy + badge_r),
        (badge_cx - int(badge_r * 0.866), badge_cy + int(badge_r * 0.5)),
        (badge_cx - int(badge_r * 0.866), badge_cy - int(badge_r * 0.5))
    ]
    draw.polygon(badge_pts, fill=(34, 197, 94, 240), outline=(255, 255, 255, 230), width=2)
    
    # Roman Numeral "I" in impact font
    draw.text((badge_cx - 6, badge_cy - 22), "I", font=font_roman, fill=(255, 255, 255, 255))

    # "STAGE I" label beside crest
    draw.text((102, 42), "STAGE I", font=font_sub, fill=(34, 197, 94, 255))
    draw.text((102, 60), "LEVEL 1", font=font_tiny, fill=(160, 175, 190, 240))

    # Character Name in center
    draw.text((195, 42), data["name"], font=font_title, fill=(255, 255, 255, 255))

    # Right: HP & Element Badge
    draw.text((W - 200, 46), data["hp"], font=font_bold_lg, fill=(239, 68, 68, 255))
    # Tactical element badge
    dx, dy = W - 58, 60
    draw.polygon([(dx, dy - 16), (dx + 16, dy), (dx, dy + 16), (dx - 16, dy)], fill=(34, 197, 94, 255), outline=(255, 255, 255, 220), width=1)
    draw.text((dx - 5, dy - 10), "★", font=font_desc, fill=(15, 23, 42, 255))

    # ==================== SUB-BANNER (CARD TYPE) ====================
    draw.rectangle([32, 96, W - 32, 122], fill=(26, 35, 44, 230))
    draw.text((45, 100), f"NO. {data['num']} • {data['class']}", font=font_sub, fill=(34, 197, 94, 240))
    # Standart badge pill
    draw.rectangle([W - 145, 98, W - 42, 120], fill=(34, 197, 94, 220))
    draw.text((W - 135, 102), "STANDART", font=font_tiny, fill=(15, 23, 42, 255))

    # ==================== ARTWORK WINDOW (RAMKA) ====================
    ax, ay, aw, ah = 38, 130, 724, 460
    
    char_src = Image.open(src_path).convert("RGBA")
    c_w, c_h = char_src.size
    
    scale = max(aw / c_w, ah / c_h)
    target_w, target_h = int(c_w * scale), int(c_h * scale)
    char_resized = char_src.resize((target_w, target_h), Image.Resampling.LANCZOS)
    
    crop_x = (target_w - aw) // 2
    crop_y = int((target_h - ah) * data["crop_focus"])
    crop_y = max(0, min(crop_y, target_h - ah))
    
    art_crop = char_resized.crop((crop_x, crop_y, crop_x + aw, crop_y + ah))
    
    # HDR Enhancement
    art_rgb = art_crop.convert("RGB")
    art_c = ImageEnhance.Contrast(art_rgb).enhance(1.15)
    art_s = ImageEnhance.Sharpness(art_c).enhance(1.25)
    art_col = ImageEnhance.Color(art_s).enhance(1.08)
    art_crop = art_col.convert("RGBA")

    # Paste into card
    card.paste(art_crop, (ax, ay))

    # Architectural Metallic Frame around Artwork (Window Bevel)
    frame_draw = ImageDraw.Draw(card)
    frame_draw.rectangle([ax - 4, ay - 4, ax + aw + 4, ay + ah + 4], outline=(40, 52, 65, 255), width=3)
    frame_draw.rectangle([ax, ay, ax + aw, ay + ah], outline=(34, 197, 94, 220), width=2)
    
    # Corner Rivets on Frame
    for rx, ry in [(ax, ay), (ax + aw, ay), (ax, ay + ah), (ax + aw, ay + ah)]:
        frame_draw.rectangle([rx - 5, ry - 5, rx + 5, ry + 5], fill=(225, 235, 245, 255), outline=(15, 23, 42, 255))

    # ==================== INFO STRIP (BELOW ART) ====================
    strip_y = ay + ah + 8
    frame_draw.rectangle([32, strip_y, W - 32, strip_y + 26], fill=(22, 29, 37, 240))
    frame_draw.text((45, strip_y + 4), data["info"], font=font_sub, fill=(185, 200, 215, 240))
    frame_draw.text((W - 145, strip_y + 4), "LVL 1 // FXC", font=font_sub, fill=(34, 197, 94, 240))

    # ==================== POKEMON MOVE / ATTACK BOX ====================
    box_y = strip_y + 36
    box_h = 320
    # Attack Box Container
    frame_draw.rectangle([32, box_y, W - 32, box_y + box_h], fill=(18, 24, 31, 240), outline=(48, 62, 78, 220), width=2)
    # Left vertical accent line
    frame_draw.line([(32, box_y), (32, box_y + box_h)], fill=em_color, width=4)

    # MOVE 1
    m1_y = box_y + 16
    # Cost badge
    frame_draw.rectangle([48, m1_y - 2, 142, m1_y + 26], fill=(30, 41, 59, 255), outline=(74, 222, 128, 180))
    frame_draw.text((56, m1_y + 2), data["move1_cost"], font=font_sub, fill=(74, 222, 128, 255))
    
    # Move Name
    frame_draw.text((156, m1_y - 1), data["move1_name"], font=font_bold_lg, fill=(255, 255, 255, 255))
    
    # Damage
    frame_draw.text((W - 90, m1_y - 3), data["move1_dmg"], font=font_dmg, fill=(255, 255, 255, 255))
    
    # Wrapped Description
    draw_wrapped_text(frame_draw, data["move1_desc"], 50, m1_y + 36, 680, font_desc, (185, 200, 215, 240), line_height=20)

    # Divider between Move 1 and Move 2
    div_y = m1_y + 92
    frame_draw.line([(48, div_y), (W - 48, div_y)], fill=(45, 58, 72, 180), width=1)

    # MOVE 2 (Ultimate / Signature Ability)
    m2_y = div_y + 16
    # Cost badge
    frame_draw.rectangle([48, m2_y - 2, 150, m2_y + 26], fill=(30, 41, 59, 255), outline=(239, 68, 68, 180))
    frame_draw.text((54, m2_y + 2), data["move2_cost"], font=font_sub, fill=(239, 68, 68, 255))
    
    # Move Name
    frame_draw.text((165, m2_y - 1), data["move2_name"], font=font_bold_lg, fill=(255, 255, 255, 255))
    
    # Damage
    frame_draw.text((W - 105, m2_y - 3), data["move2_dmg"], font=font_dmg, fill=(255, 255, 255, 255))
    
    # Wrapped Description
    draw_wrapped_text(frame_draw, data["move2_desc"], 50, m2_y + 36, 680, font_desc, (185, 200, 215, 240), line_height=20)

    # ==================== WEAKNESS / RESISTANCE / RETREAT ====================
    telem_y = box_y + box_h + 10
    frame_draw.rectangle([32, telem_y, W - 32, telem_y + 34], fill=(22, 29, 37, 240), outline=(35, 45, 55, 200))
    
    frame_draw.text((45, telem_y + 8), f"WEAKNESS: {data['weak']}", font=font_sub, fill=(239, 68, 68, 240))
    frame_draw.text((310, telem_y + 8), f"RESISTANCE: {data['res']}", font=font_sub, fill=(56, 189, 248, 240))
    frame_draw.text((W - 220, telem_y + 8), f"RETREAT: {data['retreat']}", font=font_sub, fill=(250, 204, 21, 240))

    # ==================== COLLECTOR FOOTER ====================
    foot_y = telem_y + 44
    frame_draw.text((45, foot_y), "Illus. FX TDM Esports Lab", font=font_tiny, fill=(140, 155, 170, 220))
    frame_draw.text((250, foot_y), f"© 2026 PUBG TDM ARENA • CARD {data['num']} • STANDART LEVEL I", font=font_tiny, fill=(140, 155, 170, 220))

    # Rarity Gem & Holo Stamp Box
    stamp_x, stamp_y = W - 110, foot_y - 8
    frame_draw.rectangle([stamp_x, stamp_y, stamp_x + 65, stamp_y + 24], fill=(30, 41, 59, 240), outline=em_color, width=1)
    frame_draw.text((stamp_x + 8, stamp_y + 4), "★ FX TCG", font=font_tiny, fill=em_color)

    return card

for idx, src in enumerate(SOURCES):
    data = CARD_DATA[idx]
    print(f"Creating Pokemon-Style Serious PUBG Card {idx + 1}: {data['name']}...")
    card_img = render_pokemon_pubg_card(src, data, idx)
    
    out_file = os.path.join(OUT_DIR, f"card_0{idx + 1}.png")
    card_img.save(out_file, "PNG", quality=95)
    print(f"-> Successfully saved: {out_file}")

print("ALL 5 POKEMON-STYLE SERIOUS PUBG CARDS COMPLETED!")
