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

font_title = get_font("bahnschrift.ttf", 30)
font_bold_lg = get_font("segoeuib.ttf", 25)
font_roman = get_font("impact.ttf", 36)
font_dmg = get_font("impact.ttf", 34)
font_body = get_font("segoeuib.ttf", 17)
font_desc = get_font("segoeui.ttf", 14)
font_sub = get_font("consolab.ttf", 13)
font_tiny = get_font("consolab.ttf", 11)
font_italic = get_font("segoeuii.ttf", 13)

CARD_SPECS = [
    {
        "id": "FX-01",
        "num": "01/25",
        "name": "RAVEN VALKYRIE",
        "class": "TACTICAL OPERATIVE // ASSAULT",
        "hp": "130 HP",
        "element": "ASSAULT",
        "info": "HT: 1.74M • WT: 58KG • SQUAD SPECIALIST",
        # Exact cropping box (left, top, right, bottom) in original 576x1024
        # Fully preserves head, headband, peace sign hand, and shoulders
        "crop_box": (0, 160, 576, 680),
        "perk_name": "GHOST STEP // STEALTH PROTOCOL",
        "perk_desc": "When HP is above 50%, movement noise is reduced by 75% and initial assault burst gains +15% headshot damage.",
        "move1_cost": "[5.56] [5.56]",
        "move1_name": "M416 CLAW BURST",
        "move1_dmg": "70",
        "move1_desc": "Fires a 5-round high-velocity burst with zero recoil climb. Deals +20 bonus damage if the target is in the open.",
        "move2_cost": "[ULT] [5.56]",
        "move2_name": "RAVEN SHADOW DIVE",
        "move2_dmg": "120",
        "move2_desc": "Deploys tactical dark feathers into combat stealth, executing an unblockable armor-piercing strike.",
        "stats": {"FIREPOWER": 84, "ACCURACY": 92, "SURVIVAL": 76, "MOBILITY": 88},
        "weak": "SNIPER x2",
        "res": "SMG -20",
        "retreat": "1 COIN",
        "lore": '"Her customized M416 leaves no echo in the ruins of Pochinki."',
        "accent": (74, 222, 128)
    },
    {
        "id": "FX-02",
        "num": "02/25",
        "name": "SPIKED VANGUARD",
        "class": "TACTICAL OPERATIVE // HEAVY ASSAULT",
        "hp": "140 HP",
        "element": "HEAVY",
        "info": "HT: 1.70M • WT: 55KG • BIKER REBEL",
        # Crop 585x1024: Preserves spikes on helmet (y=190), face, gloves, suspenders
        "crop_box": (0, 180, 585, 700),
        "perk_name": "SPIKED DEFENSE // BULLET REBOUND",
        "perk_desc": "Level-3 spiked helmet reduces incoming headshot damage by 40% and reflects 15 kinetic damage back to attackers.",
        "move1_cost": "[7.62] [7.62]",
        "move1_name": "BERYL M762 BREAKER",
        "move1_dmg": "80",
        "move1_desc": "Heavy 7.62mm kinetic barrage that shatters enemy level-2 body shields on direct impact.",
        "move2_cost": "[ULT] [7.62]",
        "move2_name": "GOLD HORN OVERDRIVE",
        "move2_dmg": "130",
        "move2_desc": "Activates spiked skull helmet combat booster, granting temporary invulnerability for 2 battle phases.",
        "stats": {"FIREPOWER": 88, "ACCURACY": 78, "SURVIVAL": 94, "MOBILITY": 72},
        "weak": "MELEE x2",
        "res": "EXPLOSIVE -30",
        "retreat": "2 COINS",
        "lore": '"Born in the hot-drops, her spiked skull helm strikes fear into any squad."',
        "accent": (250, 204, 21)
    },
    {
        "id": "FX-03",
        "num": "03/25",
        "name": "CRIMSON SHINOBI",
        "class": "TACTICAL OPERATIVE // INFILTRATOR",
        "hp": "120 HP",
        "element": "STEALTH",
        "info": "HT: 1.68M • WT: 52KG • STEALTH ASSASSIN",
        # Crop 768x1024: Start from y=0 so RED HORNS, mask, clown nose, golden finger to lips are 100% VISIBLE!
        "crop_box": (20, 0, 748, 560),
        "perk_name": "0 dB ACOUSTIC MASKING",
        "perk_desc": "Completely hides gunfire and reload sound waves from enemy HUD radars within a 60-meter radius.",
        "move1_cost": "[.45] [.45]",
        "move1_name": "VECTOR SILENT SPRAY",
        "move1_dmg": "65",
        "move1_desc": "Suppressed submachine gun rapid burst with .45 ACP hollow-points that ignores light ballistic vests.",
        "move2_cost": "[ULT] [.45]",
        "move2_name": "SILENCE PROTOCOL // SHHH",
        "move2_dmg": "115",
        "move2_desc": "Hushes all battlefield audio for 5 seconds, delivering a devastating, unblockable backstab finisher.",
        "stats": {"FIREPOWER": 79, "ACCURACY": 86, "SURVIVAL": 72, "MOBILITY": 96},
        "weak": "SHOTGUN x2",
        "res": "RECON -25",
        "retreat": "1 COIN",
        "lore": '"One finger to the lips. By the time you hear the click, it is already over."',
        "accent": (245, 158, 11)
    },
    {
        "id": "FX-04",
        "num": "04/25",
        "name": "PLATINUM PHANTOM",
        "class": "TACTICAL OPERATIVE // NEURAL SNIPER",
        "hp": "125 HP",
        "element": "SNIPER",
        "info": "HT: 1.76M • WT: 59KG • CYBER MARKSMAN",
        # Crop 768x1024: From y=20 so platinum hair, face, hands framing cheeks, and turtleneck are 100% VISIBLE!
        "crop_box": (10, 20, 758, 560),
        "perk_name": "CRYO TARGET LOCK // AI SIGHT",
        "perk_desc": "Neural optic scanner locks onto moving targets through walls for 3s, calculating wind and bullet drop.",
        "move1_cost": "[.300] [.300]",
        "move1_name": "AWM CRYO SLUG",
        "move1_dmg": "90",
        "move1_desc": "Extreme-range magnum shot infused with sub-zero cryo propellant that slows enemy movement speed by 50%.",
        "move2_cost": "[ULT] [.300]",
        "move2_name": "NEURAL LOCK MATRIX",
        "move2_dmg": "140",
        "move2_desc": "Biometric face-scanner calculates trajectory with 99.8% precision for an instant elimination.",
        "stats": {"FIREPOWER": 95, "ACCURACY": 99, "SURVIVAL": 68, "MOBILITY": 80},
        "weak": "SMG x2",
        "res": "COLD -40",
        "retreat": "1 COIN",
        "lore": '"Her icy silver gaze is the last thing rival snipers see through their 8x scopes."',
        "accent": (56, 189, 248)
    },
    {
        "id": "FX-05",
        "num": "05/25",
        "name": "SHADOW VIPER",
        "class": "TACTICAL OPERATIVE // BLADE MASTER",
        "hp": "135 HP",
        "element": "DUELIST",
        "info": "HT: 1.71M • WT: 54KG • SHADOW DUELIST",
        # Crop 682x1024: From y=110 so silver ponytail top, face, neck, hands, and dress are 100% VISIBLE!
        "crop_box": (0, 110, 682, 630),
        "perk_name": "VIPER DANCE // AGILITY REACTION",
        "perk_desc": "Grants 35% evasion chance against enemy single-fire sniper shots and increases sprint speed by 20%.",
        "move1_cost": "[5.7] [5.7]",
        "move1_name": "P90 VIPER DANCE",
        "move1_dmg": "75",
        "move1_desc": "High-capacity 50-round circular drum spray unleashed while performing a fluid evasive dash.",
        "move2_cost": "[ULT] [BLADE]",
        "move2_name": "SILVER KATANA SLASH",
        "move2_dmg": "125",
        "move2_desc": "Draws an ultra-sharp silver katana in a blinding arc, severing all defensive fortifications.",
        "stats": {"FIREPOWER": 86, "ACCURACY": 88, "SURVIVAL": 81, "MOBILITY": 94},
        "weak": "ASSAULT x2",
        "res": "PIERCING -30",
        "retreat": "1 COIN",
        "lore": '"Grace in movement, deadly in execution. The blade queen of the Miramar arena."',
        "accent": (226, 232, 240)
    }
]

def draw_wrapped_text(draw, text, x, y, max_w, font, fill, line_height=18):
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

def render_stat_bar(draw, label, value, x, y, width=320, height=14):
    draw.text((x, y - 2), label, font=font_sub, fill=(230, 245, 235, 255))
    draw.text((x + width - 30, y - 2), str(value), font=font_sub, fill=(255, 255, 255, 255))
    
    # Track
    bar_x = x + 105
    bar_w = width - 145
    draw.rectangle([bar_x, y + 2, bar_x + bar_w, y + 10], fill=(15, 35, 22, 255), outline=(34, 197, 94, 180))
    
    # 10 Segments
    filled_segments = int((value / 100.0) * 10)
    seg_w = (bar_w - 9) // 10
    for s in range(10):
        sx = bar_x + 1 + s * (seg_w + 1)
        if s < filled_segments:
            draw.rectangle([sx, y + 3, sx + seg_w, y + 9], fill=(34, 197, 94, 255))
        else:
            draw.rectangle([sx, y + 3, sx + seg_w, y + 9], fill=(20, 48, 30, 255))

def create_master_pokemon_card(src_path, data, idx):
    # =========================================================================
    # 1. BASE CARD STOCK: FULL OCH YASHIL (LIGHT GREEN / TACTICAL GRASS TCG)
    # =========================================================================
    card = Image.new("RGBA", (W, H), (42, 168, 86, 255))
    draw = ImageDraw.Draw(card)

    # Rich radial gradient and cyber camo texture in Light Green
    bg_overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bg_d = ImageDraw.Draw(bg_overlay)
    
    # Top-to-bottom tactical light-green gradient
    for y in range(H):
        ratio = y / H
        # From vibrant light green (#4ADE80) at top to deep grass green (#15803D) at bottom
        r = int(74 * (1 - ratio) + 21 * ratio)
        g = int(222 * (1 - ratio) + 128 * ratio)
        b = int(128 * (1 - ratio) + 61 * ratio)
        bg_d.line([(0, y), (W, y)], fill=(r, g, b, 255))

    # Fine carbon/cyber texture
    for x in range(0, W, 8):
        bg_d.line([(x, 0), (x, H)], fill=(255, 255, 255, 8), width=1)
    for y in range(0, H, 8):
        bg_d.line([(0, y), (W, y)], fill=(0, 0, 0, 12), width=1)

    card = Image.alpha_composite(card, bg_overlay)
    draw = ImageDraw.Draw(card)

    # Outer Card Bevel & Border (Heavy tactical metallic light green)
    cut = 28
    outer_poly = [
        (cut, 10), (W - cut, 10), (W - 10, cut),
        (W - 10, H - cut), (W - cut, H - 10),
        (cut, H - 10), (10, H - cut), (10, cut)
    ]
    draw.polygon(outer_poly, outline=(134, 239, 172, 255), width=5)
    
    # Inner gold-titanium hairline
    inner_poly = [
        (cut + 5, 17), (W - cut - 5, 17), (W - 17, cut + 5),
        (W - 17, H - cut - 5), (W - cut - 5, H - 17),
        (cut + 5, H - 17), (17, H - cut - 5), (17, cut + 5)
    ]
    draw.polygon(inner_poly, outline=(10, 40, 20, 200), width=2)

    # Corner brackets (Titanium White)
    for bx, by in [(32, 10), (W - 72, 10), (32, H - 13), (W - 72, H - 13)]:
        draw.line([(bx, by), (bx + 40, by)], fill=(255, 255, 255, 240), width=4)

    # =========================================================================
    # 2. TOP HEADER BAR: ROMAN NUMERAL "I", CARD NAME, HP, ELEMENT
    # =========================================================================
    header_poly = [(26, 24), (W - 26, 24), (W - 22, 84), (22, 84)]
    draw.polygon(header_poly, fill=(8, 26, 16, 245), outline=(134, 239, 172, 240), width=2)

    # ROMAN NUMERAL "I" CREST (Hexagonal Shield)
    cx, cy, r_crest = 58, 54, 24
    badge_pts = [
        (cx, cy - r_crest),
        (cx + int(r_crest * 0.866), cy - int(r_crest * 0.5)),
        (cx + int(r_crest * 0.866), cy + int(r_crest * 0.5)),
        (cx, cy + r_crest),
        (cx - int(r_crest * 0.866), cy + int(r_crest * 0.5)),
        (cx - int(r_crest * 0.866), cy - int(r_crest * 0.5))
    ]
    draw.polygon(badge_pts, fill=(34, 197, 94, 255), outline=(255, 255, 255, 255), width=2)
    draw.text((cx - 6, cy - 22), "I", font=font_roman, fill=(255, 255, 255, 255))

    # "STAGE I" label
    draw.text((92, 38), "STAGE I", font=font_sub, fill=(134, 239, 172, 255))
    draw.text((92, 55), "LEVEL 1", font=font_tiny, fill=(200, 230, 210, 240))

    # Character Name
    draw.text((180, 38), data["name"], font=font_title, fill=(255, 255, 255, 255))

    # HP & Tactical Element Diamond
    draw.text((W - 195, 41), data["hp"], font=font_bold_lg, fill=(239, 68, 68, 255))
    dx, dy = W - 52, 54
    draw.polygon([(dx, dy - 15), (dx + 15, dy), (dx, dy + 15), (dx - 15, dy)], fill=(74, 222, 128, 255), outline=(255, 255, 255, 240), width=1)
    draw.text((dx - 5, dy - 10), "★", font=font_desc, fill=(10, 30, 18, 255))

    # Sub-banner
    draw.rectangle([26, 88, W - 26, 114], fill=(12, 36, 22, 240), outline=(74, 222, 128, 180), width=1)
    draw.text((38, 92), f"NO. {data['num']} • {data['class']} • PUBG TDM", font=font_sub, fill=(187, 247, 208, 255))
    # Standart green badge
    draw.rectangle([W - 140, 90, W - 34, 112], fill=(34, 197, 94, 255))
    draw.text((W - 130, 94), "STANDART", font=font_tiny, fill=(10, 30, 18, 255))

    # =========================================================================
    # 3. ARCHITECTURAL ART WINDOW (PRECISE FIT: NO HEAD/HORN/FACE CROPPING!)
    # =========================================================================
    ax, ay, aw, ah = 32, 120, 736, 470
    
    # Load source image
    src_img = Image.open(src_path).convert("RGBA")
    
    # Crop precisely using data["crop_box"] which guarantees head/face/hands are preserved
    c_box = data["crop_box"]
    cropped = src_img.crop(c_box)
    
    # Scale cropped subject to fit cleanly into window (aw x ah)
    cw, ch = cropped.size
    scale = min(aw / cw, ah / ch)
    sw, sh = int(cw * scale), int(ch * scale)
    scaled_subject = cropped.resize((sw, sh), Image.Resampling.LANCZOS)
    
    # Art window canvas with cyber arena backdrop
    art_canvas = Image.new("RGBA", (aw, ah), (10, 24, 16, 255))
    art_draw = ImageDraw.Draw(art_canvas)
    
    # Ambient radial glow inside window
    for r in range(int(aw * 0.6), 0, -15):
        f = 1.0 - (r / (aw * 0.6))
        c_r = int(10 + data["accent"][0] * 0.25 * f)
        c_g = int(24 + data["accent"][1] * 0.25 * f)
        c_b = int(16 + data["accent"][2] * 0.25 * f)
        art_draw.ellipse([aw // 2 - r, ah // 2 - r, aw // 2 + r, ah // 2 + r], fill=(c_r, c_g, c_b, 255))
        
    # Cyber grid inside art window
    for gx in range(0, aw, 32):
        art_draw.line([(gx, 0), (gx, ah)], fill=(74, 222, 128, 18), width=1)
    for gy in range(0, ah, 32):
        art_draw.line([(gy, 0), (aw, gy)], fill=(74, 222, 128, 18), width=1)

    # Paste scaled subject centered in window (horizontally centered, anchored from bottom/center)
    px = (aw - sw) // 2
    py = (ah - sh) // 2
    art_canvas.paste(scaled_subject, (px, py), scaled_subject if scaled_subject.mode == 'RGBA' else None)

    # HDR contrast on art
    rgb_art = art_canvas.convert("RGB")
    enh_c = ImageEnhance.Contrast(rgb_art).enhance(1.16)
    enh_s = ImageEnhance.Sharpness(enh_c).enhance(1.28)
    art_final = enh_s.convert("RGBA")

    # Paste final art into card
    card.paste(art_final, (ax, ay))

    # Metallic Frame around Art Window (Titanium bevel & corner rivets)
    draw.rectangle([ax - 3, ay - 3, ax + aw + 3, ay + ah + 3], outline=(15, 35, 22, 255), width=3)
    draw.rectangle([ax, ay, ax + aw, ay + ah], outline=(74, 222, 128, 240), width=2)
    for rx, ry in [(ax, ay), (ax + aw, ay), (ax, ay + ah), (ax + aw, ay + ah)]:
        draw.rectangle([rx - 4, ry - 4, rx + 4, ry + 4], fill=(240, 255, 245, 255), outline=(10, 30, 18, 255))

    # =========================================================================
    # 4. TELEMETRY & INFO STRIP (BELOW ART)
    # =========================================================================
    strip_y = ay + ah + 6
    draw.rectangle([26, strip_y, W - 26, strip_y + 24], fill=(10, 30, 18, 245), outline=(74, 222, 128, 160))
    draw.text((38, strip_y + 4), data["info"], font=font_sub, fill=(200, 240, 215, 255))
    draw.text((W - 165, strip_y + 4), "LVL 1 // FX ARENA", font=font_sub, fill=(134, 239, 172, 255))

    # =========================================================================
    # 5. [PASSIVE PERK] ABILITY BOX (POKEMON POKE-BODY / ABILITY MODULE)
    # =========================================================================
    perk_y = strip_y + 30
    perk_h = 66
    draw.rectangle([26, perk_y, W - 26, perk_y + perk_h], fill=(8, 24, 16, 240), outline=(74, 222, 128, 220), width=2)
    # Red/Gold Ability Badge
    draw.rectangle([38, perk_y + 8, 180, perk_y + 28], fill=(239, 68, 68, 255), outline=(255, 255, 255, 220))
    draw.text((44, perk_y + 11), "★ TACTICAL PERK", font=font_sub, fill=(255, 255, 255, 255))
    draw.text((192, perk_y + 9), data["perk_name"], font=font_bold_lg, fill=(255, 255, 255, 255))
    draw_wrapped_text(draw, data["perk_desc"], 38, perk_y + 34, 715, font_desc, (200, 230, 210, 240), line_height=15)

    # =========================================================================
    # 6. COMBAT MOVE 1 & MOVE 2 BOXES (STRUCTURED TCG ATTACKS)
    # =========================================================================
    m1_y = perk_y + perk_h + 8
    m1_h = 76
    draw.rectangle([26, m1_y, W - 26, m1_y + m1_h], fill=(8, 24, 16, 240), outline=(50, 120, 80, 200), width=1)
    # Left accent green stripe
    draw.line([(26, m1_y), (26, m1_y + m1_h)], fill=(74, 222, 128, 255), width=4)
    # Cost badge
    draw.rectangle([38, m1_y + 8, 126, m1_y + 28], fill=(20, 48, 30, 255), outline=(74, 222, 128, 200))
    draw.text((44, m1_y + 11), data["move1_cost"], font=font_sub, fill=(134, 239, 172, 255))
    # Move Name
    draw.text((138, m1_y + 7), data["move1_name"], font=font_bold_lg, fill=(255, 255, 255, 255))
    # Damage Chip
    draw.text((W - 85, m1_y + 5), data["move1_dmg"], font=font_dmg, fill=(255, 255, 255, 255))
    # Description
    draw_wrapped_text(draw, data["move1_desc"], 38, m1_y + 34, 715, font_desc, (190, 225, 205, 240), line_height=17)

    # MOVE 2 (ULTIMATE)
    m2_y = m1_y + m1_h + 6
    m2_h = 76
    draw.rectangle([26, m2_y, W - 26, m2_y + m2_h], fill=(8, 24, 16, 240), outline=(50, 120, 80, 200), width=1)
    draw.line([(26, m2_y), (26, m2_y + m2_h)], fill=(239, 68, 68, 255), width=4)
    # Cost badge
    draw.rectangle([38, m2_y + 8, 134, m2_y + 28], fill=(45, 18, 18, 255), outline=(239, 68, 68, 200))
    draw.text((44, m2_y + 11), data["move2_cost"], font=font_sub, fill=(254, 202, 202, 255))
    # Move Name
    draw.text((146, m2_y + 7), data["move2_name"], font=font_bold_lg, fill=(255, 255, 255, 255))
    # Damage Chip
    draw.text((W - 95, m2_y + 5), data["move2_dmg"], font=font_dmg, fill=(255, 255, 255, 255))
    # Description
    draw_wrapped_text(draw, data["move2_desc"], 38, m2_y + 34, 715, font_desc, (190, 225, 205, 240), line_height=17)

    # =========================================================================
    # 7. BATTLE ATTRIBUTES (4 SEGMENTED TELEMETRY STAT METERS - NO DEAD SPACE!)
    # =========================================================================
    stat_y = m2_y + m2_h + 8
    stat_h = 56
    draw.rectangle([26, stat_y, W - 26, stat_y + stat_h], fill=(10, 28, 18, 245), outline=(74, 222, 128, 180), width=1)
    
    st = data["stats"]
    render_stat_bar(draw, "FIREPOWER", st["FIREPOWER"], 40, stat_y + 12, width=340)
    render_stat_bar(draw, "SURVIVAL", st["SURVIVAL"], 420, stat_y + 12, width=340)
    render_stat_bar(draw, "ACCURACY", st["ACCURACY"], 40, stat_y + 34, width=340)
    render_stat_bar(draw, "MOBILITY", st["MOBILITY"], 420, stat_y + 34, width=340)

    # =========================================================================
    # 8. WEAKNESS / RESISTANCE / RETREAT ROW
    # =========================================================================
    telem_y = stat_y + stat_h + 6
    draw.rectangle([26, telem_y, W - 26, telem_y + 28], fill=(8, 24, 16, 240), outline=(50, 100, 70, 180))
    draw.text((40, telem_y + 6), f"WEAKNESS: {data['weak']}", font=font_sub, fill=(239, 68, 68, 255))
    draw.text((310, telem_y + 6), f"RESISTANCE: {data['res']}", font=font_sub, fill=(56, 189, 248, 255))
    draw.text((W - 225, telem_y + 6), f"RETREAT: {data['retreat']}", font=font_sub, fill=(250, 204, 21, 255))

    # =========================================================================
    # 9. TACTICAL COMBAT LORE / FLAVOR QUOTE
    # =========================================================================
    lore_y = telem_y + 34
    draw.text((40, lore_y), data["lore"], font=font_italic, fill=(210, 240, 220, 230))

    # =========================================================================
    # 10. COLLECTOR FOOTER
    # =========================================================================
    foot_y = lore_y + 24
    draw.text((40, foot_y), "Illus. FX TDM Esports Lab", font=font_tiny, fill=(15, 45, 25, 255))
    draw.text((250, foot_y), f"© 2026 PUBG TDM ARENA • CARD {data['num']} • STANDART LEVEL I", font=font_tiny, fill=(15, 45, 25, 255))

    # Holographic Foil Stamp Box
    stamp_x, stamp_y = W - 110, foot_y - 6
    draw.rectangle([stamp_x, stamp_y, stamp_x + 72, stamp_y + 22], fill=(10, 30, 18, 255), outline=(134, 239, 172, 255), width=1)
    draw.text((stamp_x + 8, stamp_y + 4), "★ FX TCG", font=font_tiny, fill=(134, 239, 172, 255))

    return card

for idx, src in enumerate(SOURCES):
    data = CARD_SPECS[idx]
    print(f"Creating Master Pokemon-Style Light-Green PUBG Card {idx + 1}: {data['name']}...")
    card_img = create_master_pokemon_card(src, data, idx)
    
    out_file = os.path.join(OUT_DIR, f"card_0{idx + 1}.png")
    card_img.save(out_file, "PNG", quality=95)
    print(f"-> Successfully saved: {out_file}")

print("ALL 5 MASTER LIGHT-GREEN POKEMON-STYLE PUBG CARDS COMPLETED!")
