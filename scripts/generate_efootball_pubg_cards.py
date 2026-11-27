"""
generate_efootball_pubg_cards.py
Generates AAA eFootball-style PUBG Mobile Trading Cards for Cards 1 to 5:
- Uses clean GrabCut cutouts (NO boxed frame/insets!)
- Custom dark glowing green PUBG cyber-arena battlefield background
- Stacked neon-green chevrons on left (exact eFootball motif)
- Vertical bold neon-green cyber text on right ("PUBG OPERATIVE // FX TDM")
- Top-left: Rating number (95-99) + Roman numeral 'I' (Level 1) + PUBG tactical badge
- Bottom: Angled sleek banner with Character Name, 'STANDART', 5 stars, and FX circular esports logo
- Outer beveled neon-green frame with chamfered corners
"""

import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'
import sys
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageChops

# Card Dimensions (720x1020, standard gaming card aspect ratio)
WIDTH = 720
HEIGHT = 1020

# Fonts from Windows
FONT_DIR = "C:/Windows/Fonts"
FONT_AGENCY_BOLD = os.path.join(FONT_DIR, "AGENCYB.TTF")
FONT_IMPACT = os.path.join(FONT_DIR, "impact.ttf")
FONT_ARIAL_BLACK = os.path.join(FONT_DIR, "ariblk.ttf")
FONT_SEGOE_BOLD = os.path.join(FONT_DIR, "segoeuib.ttf")

def get_font(path, size, fallback=FONT_IMPACT):
    try:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
        elif os.path.exists(fallback):
            return ImageFont.truetype(fallback, size)
    except Exception:
        pass
    return ImageFont.load_default()

def ensure_card16_bg_collage(cutouts_dir):
    """
    Ensures the color-graded urban Tokyo cyberpunk collage background for Card 16 is generated and cached.
    Palette: #041a0d base shadows, #0f3d22 midtones, #22c55e & #86efac glowing highlights, warm gold accents.
    """
    cache_path = os.path.join(cutouts_dir, "card_16_bg_collage.png")
    if os.path.exists(cache_path):
        return cache_path
        
    src_paths = [
        "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792654255811_73af6699.png",
        os.path.join(cutouts_dir, "src_thumb.png")
    ]
    src_path = None
    for sp in src_paths:
        if os.path.exists(sp):
            src_path = sp
            break
            
    cutout_path = os.path.join(cutouts_dir, "cutout_16.png")
    if not src_path or not os.path.exists(cutout_path):
        return None
        
    try:
        import cv2
        src_cv = cv2.imread(src_path)
        cutout_cv = cv2.imread(cutout_path, cv2.IMREAD_UNCHANGED)
        mask = (cutout_cv[:, :, 3] > 5).astype(np.uint8) * 255
        # Clean gun in top-left (rows 120..380, cols 0..250) so it does NOT appear next to head
        mask[120:380, :250] = 255
        # Clean poster in bottom-left (rows 580..1024, cols 0..250) so no letters appear in arm gap
        mask[580:, :250] = 255
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
        dilated_mask = cv2.dilate(mask, kernel)
        inpainted_bgr = cv2.inpaint(src_cv, dilated_mask, 15, cv2.INPAINT_TELEA)
        inpainted_rgb = cv2.cvtColor(inpainted_bgr, cv2.COLOR_BGR2RGB)
        
        arr = inpainted_rgb.astype(np.float32)
        luma = 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]
        luma /= 255.0
        
        pmin, pmax = np.percentile(luma, 8), np.percentile(luma, 96)
        norm_luma = np.clip((luma - pmin) / (pmax - pmin + 1e-5), 0.0, 1.0)
        norm_luma = norm_luma ** 1.15
        
        c_shadow = np.array([4, 26, 13], dtype=np.float32)      # #041a0d
        c_mid = np.array([15, 61, 34], dtype=np.float32)        # #0f3d22
        c_bright = np.array([34, 197, 94], dtype=np.float32)    # #22c55e
        c_glow = np.array([140, 240, 180], dtype=np.float32)    # #86efac
        
        graded = np.zeros_like(arr)
        for c in range(3):
            t1 = np.clip(norm_luma / 0.35, 0.0, 1.0)
            col1 = c_shadow[c] * (1.0 - t1) + c_mid[c] * t1
            t2 = np.clip((norm_luma - 0.35) / 0.40, 0.0, 1.0)
            col2 = col1 * (1.0 - t2) + c_bright[c] * t2
            t3 = np.clip((norm_luma - 0.75) / 0.25, 0.0, 1.0)
            col3 = col2 * (1.0 - t3) + c_glow[c] * t3
            graded[:, :, c] = col3
            
        gold_tint = np.array([245, 195, 65], dtype=np.float32)
        orig_warm = (arr[:, :, 0] > arr[:, :, 2] + 25) & (norm_luma > 0.45)
        for c in range(3):
            graded[:, :, c] = np.where(orig_warm, graded[:, :, c] * 0.7 + gold_tint[c] * 0.3, graded[:, :, c])
            
        graded_img = Image.fromarray(np.clip(graded, 0, 255).astype(np.uint8))
        graded_img.save(cache_path)
        return cache_path
    except Exception as e:
        print(f"Warning: Failed to create collage cache: {e}")
        return None

def create_pubg_efootball_background(card_idx, cutouts_dir="cutouts"):
    """
    Generates a dark glowing green PUBG cyber-arena background:
    - Dark obsidian-emerald radial base
    - Perspective tactical grid
    - Glowing chevrons stacked on the left
    - Vertical bold typography on the right
    - Luminous embers, light rays & laser lines
    - For Card 16: authentic urban cyberpunk Tokyo collage from user photo
    """
    bg = Image.new("RGBA", (WIDTH, HEIGHT), (6, 22, 14, 255))
    draw = ImageDraw.Draw(bg)
    
    # 0. For Card 16: Composite the color-graded Tokyo urban cyberpunk collage
    if card_idx == 16:
        collage_path = ensure_card16_bg_collage(cutouts_dir)
        if collage_path and os.path.exists(collage_path):
            collage_img = Image.open(collage_path).convert("RGBA")
            c_scale = WIDTH / float(collage_img.width)
            cw_new = WIDTH
            ch_new = int(collage_img.height * c_scale)
            collage_scaled = collage_img.resize((cw_new, ch_new), Image.Resampling.LANCZOS)
            bg.paste(collage_scaled.crop((0, 0, WIDTH, HEIGHT)), (0, 0))
            draw = ImageDraw.Draw(bg)
    
    # 1. Radial glow behind character torso/head
    center_x, center_y = WIDTH // 2, int(HEIGHT * 0.40)
    radius_max = int(WIDTH * 0.78)
    
    # Create radial gradient overlay
    rad_img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    rad_draw = ImageDraw.Draw(rad_img)
    for r in range(radius_max, 0, -5):
        t = 1.0 - (r / radius_max)
        alpha = int(145 * (t ** 1.7))
        green_val = int(30 + 120 * t)
        rad_draw.ellipse(
            [center_x - r, center_y - r, center_x + r, center_y + r],
            fill=(8, green_val, 28, alpha)
        )
    bg = Image.alpha_composite(bg, rad_img)
    draw = ImageDraw.Draw(bg)
    
    # 2. Tactical Perspective Cyber Grid in bottom half
    grid_img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    grid_draw = ImageDraw.Draw(grid_img)
    horizon_y = int(HEIGHT * 0.44)
    
    # Perspective rays from vanishing point
    vp_x, vp_y = WIDTH // 2, horizon_y
    for angle_deg in range(-76, 77, 11):
        rad = math.radians(angle_deg)
        x2 = vp_x + math.sin(rad) * 950
        y2 = vp_y + math.cos(rad) * 950
        grid_draw.line([(vp_x, vp_y), (x2, y2)], fill=(74, 222, 128, 40), width=1)
        
    # Horizontal grid lines with increasing spacing towards bottom
    for i in range(1, 15):
        y_pos = horizon_y + int((i / 14.0) ** 1.8 * (HEIGHT - horizon_y))
        alpha = int(18 + 45 * (i / 14.0))
        grid_draw.line([(0, y_pos), (WIDTH, y_pos)], fill=(74, 222, 128, alpha), width=1)
        
    bg = Image.alpha_composite(bg, grid_img)
    draw = ImageDraw.Draw(bg)
    
    # Chevrons are drawn in foreground HUD layer on top of character per user design request!
    
    # 4. Vertical Bold Typography on Right Edge (omitted on Card 16 to showcase dedicated HUD module)
    if card_idx != 16:
        vert_text_img = Image.new("RGBA", (HEIGHT, 220), (0, 0, 0, 0))
        vert_draw = ImageDraw.Draw(vert_text_img)
        
        font_vert_large = get_font(FONT_AGENCY_BOLD, 68, FONT_IMPACT)
        font_vert_small = get_font(FONT_AGENCY_BOLD, 30, FONT_IMPACT)
        
        # Text line 1: PUBG OPERATIVE
        vert_draw.text((35, 15), "PUBG OPERATIVE", font=font_vert_large, fill=(74, 222, 128, 235))
        vert_draw.text((37, 17), "PUBG OPERATIVE", font=font_vert_large, fill=(22, 163, 74, 120))
        # Text line 2: FX TDM BATTLE ARENA // 2026
        vert_draw.text((38, 92), "FX TDM BATTLE ARENA // 2026", font=font_vert_small, fill=(187, 247, 208, 190))
        
        # Rotate 90 degrees counter-clockwise
        vert_rotated = vert_text_img.rotate(90, expand=True)
        bg.alpha_composite(vert_rotated, (WIDTH - 150, int(HEIGHT * 0.08)))
        draw = ImageDraw.Draw(bg)
    
    # 5. Glowing embers and particle sparks
    np.random.seed(42 + card_idx * 17)
    part_img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    part_draw = ImageDraw.Draw(part_img)
    for _ in range(70):
        px = np.random.randint(20, WIDTH - 20)
        py = np.random.randint(60, HEIGHT - 100)
        pr = np.random.uniform(1.2, 3.8)
        pa = np.random.randint(60, 210)
        col = (74, 222, 128, pa) if np.random.rand() > 0.22 else (250, 204, 21, pa)
        part_draw.ellipse([px - pr, py - pr, px + pr, py + pr], fill=col)
        part_draw.ellipse([px - pr*2.2, py - pr*2.2, px + pr*2.2, py + pr*2.2], fill=(col[0], col[1], col[2], int(pa * 0.3)))
        
    bg = Image.alpha_composite(bg, part_img)
    draw = ImageDraw.Draw(bg)
    
    # 6. Diagonal Speed Lines in Background (omitted on Card 16 so Japanese elements & HUD are clean and unsliced)
    if card_idx != 16:
        for offset in range(-200, WIDTH + 400, 150):
            draw.line([(offset, 0), (offset - 280, HEIGHT)], fill=(34, 197, 94, 18), width=2)
        
    return bg

def apply_neon_rim_glow(character_cutout, glow_color=(74, 222, 128), intensity=0.45):
    """
    Creates an outer neon rim light behind the character silhouette.
    Uses smart outer-only subtraction so the glow never sits underneath
    the character's anti-aliased hair, face, or clothing edges.
    """
    alpha = character_cutout.split()[3]
    dilated = alpha.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(radius=5))
    outer_glow = ImageChops.subtract(dilated, alpha)
    
    # Scale intensity to soft esports ambient level
    arr = np.array(outer_glow, dtype=np.float32) * float(intensity)
    outer_glow = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    
    glow_layer = Image.new("RGBA", character_cutout.size, (glow_color[0], glow_color[1], glow_color[2], 0))
    glow_layer.putalpha(outer_glow)
    return glow_layer

def apply_card16_dual_rim_glow(character_cutout, top_color=(239, 68, 68), bot_color=(74, 222, 128), intensity=0.55):
    """
    Dual rim glow for Card 16 (Tuxedo Devil):
    - Top devil horns aura: glowing cyberpunk red (#EF4444)
    - Tuxedo shoulders/torso aura: signature emerald green (#4ADE80)
    Smooth transition between the two around the neck/collar.
    """
    alpha = character_cutout.split()[3]
    dilated = alpha.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(radius=5))
    outer_glow = ImageChops.subtract(dilated, alpha)
    
    glow_arr = np.array(outer_glow, dtype=np.float32) * float(intensity)
    outer_glow_scaled = np.clip(glow_arr, 0, 255).astype(np.uint8)
    
    h, w = character_cutout.size[1], character_cutout.size[0]
    color_map = np.zeros((h, w, 3), dtype=np.float32)
    y_coords = np.linspace(0, 1, h)[:, None]
    
    # Horns occupy the top ~25% of the cutout. Transition zone between 0.22 and 0.34
    t = np.clip((y_coords - 0.22) / 0.12, 0.0, 1.0)
    t = t * t * (3 - 2 * t)  # Smoothstep
    
    for c in range(3):
        color_map[:, :, c] = top_color[c] * (1.0 - t) + bot_color[c] * t
        
    color_map = np.clip(color_map, 0, 255).astype(np.uint8)
    glow_img = Image.fromarray(color_map, mode='RGB').convert('RGBA')
    glow_img.putalpha(Image.fromarray(outer_glow_scaled, mode='L'))
    return glow_img

def draw_chevrons(draw):
    """
    Draws the 9 stacked neon green chevrons in the foreground HUD layer,
    so the character stands fully behind the chevrons, and the chevrons
    gracefully overlay on top of the character without being clipped.
    """
    chevron_start_y = int(HEIGHT * 0.76)
    chevron_spacing = 38
    for i in range(9):
        cy = chevron_start_y - i * chevron_spacing
        alpha = int(90 + i * 18)
        pts = [
            (28, cy + 18),
            (96, cy),
            (164, cy + 18),
            (164, cy + 28),
            (96, cy + 10),
            (28, cy + 28)
        ]
        # Glow layer
        draw.polygon(pts, fill=(34, 197, 94, int(alpha * 0.45)))
        # Crisp outline
        draw.line([(28, cy + 18), (96, cy), (164, cy + 18)], fill=(134, 239, 172, alpha), width=3)
        draw.line([(28, cy + 28), (96, cy + 10), (164, cy + 28)], fill=(74, 222, 128, int(alpha * 0.7)), width=1)

def draw_card16_tactical_hud_module(hud_img, hud_draw, cutouts_dir="cutouts"):
    """
    Renders the dedicated Tactical HUD Telemetry Module for Card 16 (Tuxedo Devil):
    - Chamfered dark glass box (rgba(6, 24, 14, 0.90))
    - Crisp glowing emerald outline (rgba(74, 222, 128, 0.88))
    - Header label: 'SUNRISE' with green LED status indicator
    - Vertical glowing Japanese calligraphy: 'サンライズの挑戦'
    - Tactical divider with micro telemetry ticks
    - Warning triangle hazard alert icon: tinted tactical amber-gold
    - Sub-label: 'HAZARD // 01'
    - Micro edge telemetry ticks
    """
    bx, by, bw, bh = 596, 155, 72, 365
    chamfer = 10
    box_pts = [
        (bx + chamfer, by),
        (bx + bw - chamfer, by),
        (bx + bw, by + chamfer),
        (bx + bw, by + bh - chamfer),
        (bx + bw - chamfer, by + bh),
        (bx + chamfer, by + bh),
        (bx, by + bh - chamfer),
        (bx, by + chamfer)
    ]
    # Dark tactical glass fill
    hud_draw.polygon(box_pts, fill=(6, 24, 14, 230))
    # Glowing border
    hud_draw.polygon(box_pts, outline=(74, 222, 128, 225), width=2)
    
    # Header tab
    header_h = 28
    hud_draw.polygon([
        (bx + chamfer, by),
        (bx + bw - chamfer, by),
        (bx + bw, by + chamfer),
        (bx + bw, by + header_h),
        (bx, by + header_h),
        (bx, by + chamfer)
    ], fill=(12, 45, 25, 240))
    hud_draw.line([(bx, by + header_h), (bx + bw, by + header_h)], fill=(74, 222, 128, 200), width=1)
    
    # Header Status LED & Title
    hud_draw.ellipse([bx + 8, by + 10, bx + 14, by + 16], fill=(74, 222, 128, 255))
    hud_draw.text((bx + 19, by + 6), "SUNRISE", font=get_font(FONT_AGENCY_BOLD, 15), fill=(255, 255, 255, 240))
    
    # Vertical Japanese Kanji
    kanji_paths = [
        os.path.join(cutouts_dir, "decor_16_kanji_white.png"),
        os.path.join("cutouts", "decor_16_kanji_white.png")
    ]
    kanji_path = next((p for p in kanji_paths if os.path.exists(p)), None)
    kanji_y = by + header_h + 8
    kh_target = 202
    if kanji_path:
        kanji_src = Image.open(kanji_path).convert("RGBA")
        kw_target = 48
        k_scale = kw_target / float(kanji_src.width)
        kh_target = int(kanji_src.height * k_scale)
        kanji_resized = kanji_src.resize((kw_target, kh_target), Image.Resampling.LANCZOS)
        
        k_arr = np.array(kanji_resized, dtype=np.float32)
        k_alpha = k_arr[:, :, 3]
        k_rgba = np.zeros((kh_target, kw_target, 4), dtype=np.uint8)
        for y in range(kh_target):
            ratio = y / float(kh_target)
            k_rgba[y, :, 0] = int(180 * (1 - ratio * 0.4) + 74 * (ratio * 0.4))
            k_rgba[y, :, 1] = int(245 * (1 - ratio * 0.1) + 222 * (ratio * 0.1))
            k_rgba[y, :, 2] = int(200 * (1 - ratio * 0.4) + 128 * (ratio * 0.4))
            k_rgba[y, :, 3] = np.clip(k_alpha[y, :] * 0.95, 0, 255).astype(np.uint8)
            
        kanji_tinted = Image.fromarray(k_rgba, mode="RGBA")
        k_glow_mask = kanji_tinted.split()[3].filter(ImageFilter.GaussianBlur(radius=4))
        k_glow = Image.new("RGBA", (kw_target, kh_target), (74, 222, 128, 0))
        k_glow.putalpha(Image.fromarray((np.array(k_glow_mask, dtype=np.float32) * 0.7).astype(np.uint8)))
        kanji_composite = Image.alpha_composite(k_glow, kanji_tinted)
        
        kanji_x = bx + (bw - kw_target) // 2
        hud_img.alpha_composite(kanji_composite, (kanji_x, kanji_y))
        
    # Divider line with micro telemetry ticks
    div_y = kanji_y + kh_target + 8
    hud_draw.line([(bx + 8, div_y), (bx + bw - 8, div_y)], fill=(74, 222, 128, 160), width=1)
    for tx in range(bx + 12, bx + bw - 10, 8):
        hud_draw.line([(tx, div_y - 2), (tx, div_y + 2)], fill=(134, 239, 172, 180), width=1)
        
    # Warning sign (amber-gold hazard alert)
    warn_paths = [
        os.path.join(cutouts_dir, "decor_16_warning.png"),
        os.path.join("cutouts", "decor_16_warning.png")
    ]
    warn_path = next((p for p in warn_paths if os.path.exists(p)), None)
    if warn_path:
        warn_src = Image.open(warn_path).convert("RGBA")
        ww_target = 46
        w_scale = ww_target / float(warn_src.width)
        wh_target = int(warn_src.height * w_scale)
        warn_resized = warn_src.resize((ww_target, wh_target), Image.Resampling.LANCZOS)
        
        w_arr = np.array(warn_resized, dtype=np.float32)
        w_alpha = w_arr[:, :, 3]
        w_rgba = np.zeros((wh_target, ww_target, 4), dtype=np.uint8)
        w_rgba[:, :, 0] = 250
        w_rgba[:, :, 1] = 204
        w_rgba[:, :, 2] = 21
        w_rgba[:, :, 3] = np.clip(w_alpha * 0.90, 0, 255).astype(np.uint8)
        warn_tinted = Image.fromarray(w_rgba, mode="RGBA")
        
        warn_x = bx + (bw - ww_target) // 2
        warn_y = div_y + 6
        hud_img.alpha_composite(warn_tinted, (warn_x, warn_y))
        hud_draw.text((bx + 11, warn_y + wh_target + 4), "HAZARD // 01", font=get_font(FONT_AGENCY_BOLD, 12), fill=(250, 204, 21, 230))
        
    # Micro telemetry ticks on left outer edge
    for ty in range(by + 35, by + bh - 35, 12):
        hud_draw.line([(bx - 5, ty), (bx - 1, ty)], fill=(74, 222, 128, 160), width=1)

def composite_card(card_data, cutout_path, output_png_path):
    card_idx = card_data['id']
    name = card_data['name']
    rating = card_data['rating']
    sub = card_data.get('sub', 'TACTICAL OPERATIVE')
    code = card_data.get('code', f"FX-{str(card_idx).zfill(2)}")
    
    print(f"=== Compositing eFootball PUBG Card #{card_idx}: {name} ===")
    
    # 1. Base Dark Glowing Green PUBG Background
    card_bg = create_pubg_efootball_background(card_idx, os.path.dirname(cutout_path))
    
    # 2. Load Pre-Cutout Character Image
    char_cutout = Image.open(cutout_path).convert("RGBA")
    
    # 3. Scale and Position Character to Dominate the Card
    cw, ch = char_cutout.size
    
    # Target character display height per card to ensure full body presence
    if card_idx == 1:
        target_h = int(HEIGHT * 0.81) # Torso anchors seamlessly behind bottom banner
    elif card_idx in [2, 5]:
        target_h = int(HEIGHT * 0.84) # Full legs & full satin dress anchoring behind bottom banner
    elif card_idx == 3:
        target_h = int(HEIGHT * 0.76) # Full face, horns, knees, and feet/sneakers completely shown
    elif card_idx == 7:
        target_h = int(HEIGHT * 0.83) # Full uncropped crouching body with sneakers/socks (enlarged per user request)
    elif card_idx == 8:
        target_h = int(HEIGHT * 0.83) # Mummy operative + full white sports car front (enlarged per user request)
    elif card_idx == 9:
        target_h = int(HEIGHT * 0.81) # Full uncropped winter operatives duo
    elif card_idx == 10:
        target_h = int(HEIGHT * 0.80) # Solar Falcon Striker with complete arms, hands, & hair
    elif card_idx == 6:
        target_h = int(HEIGHT * 0.81) # Syndicate Baron full natural suit shoulders
    elif card_idx == 11:
        target_h = int(HEIGHT * 0.84) # Noir Twintail real crouching pose from user photo
    elif card_idx == 12:
        target_h = int(HEIGHT * 0.83) # Glacier Godzilla full trench coat down to banner
    elif card_idx == 13:
        target_h = int(HEIGHT * 0.82) # Cyber Shark Bape hoodie full torso down to banner
    elif card_idx == 14:
        target_h = int(HEIGHT * 0.83) # Silver Rain under clear umbrella full jersey down to banner
    elif card_idx == 15:
        target_h = int(HEIGHT * 0.84) # Crimson Demon full leather jacket down to banner
    elif card_idx == 16:
        target_h = int(HEIGHT * 0.84) # Tuxedo Devil: red horns below rating, torso anchors behind banner
    else:
        target_h = int(HEIGHT * 0.78)
        
    scale = target_h / float(ch)
    new_w = int(cw * scale)
    new_h = int(ch * scale)
    
    # Ensure wide subjects fit within card width with breathing room
    if card_idx == 8 and new_w > int(WIDTH * 0.985):
        scale = (WIDTH * 0.985) / float(cw)
        new_w = int(cw * scale)
        new_h = int(ch * scale)
    elif card_idx == 12 and new_w > int(WIDTH * 0.96):
        scale = (WIDTH * 0.96) / float(cw)
        new_w = int(cw * scale)
        new_h = int(ch * scale)
    elif new_w > int(WIDTH * 1.15):
        scale = (WIDTH * 1.15) / float(cw)
        new_w = int(cw * scale)
        new_h = int(ch * scale)
        
    char_resized = char_cutout.resize((new_w, new_h), Image.Resampling.LANCZOS)
    
    # Esports contrast enhancement
    enh_contrast = ImageEnhance.Contrast(char_resized)
    char_resized = enh_contrast.enhance(1.15)
    enh_sharpness = ImageEnhance.Sharpness(char_resized)
    char_resized = enh_sharpness.enhance(1.22)
    
    # Precise positioning per character
    char_x = (WIDTH - new_w) // 2
    char_y = int(HEIGHT * 0.12)
    
    if card_idx == 1:
        char_y = int(HEIGHT * 0.125)
        char_x += 10
    elif card_idx == 2:
        # Ground Spiked Vanguard with full legs and chair
        char_y = int(HEIGHT * 0.08)
        char_x -= 5
    elif card_idx == 3:
        char_y = int(HEIGHT * 0.065)
    elif card_idx == 7:
        # Center crouching operative with full sneakers, socks, and horns
        char_y = int(HEIGHT * 0.02)
    elif card_idx == 4:
        char_y = int(HEIGHT * 0.10)
    elif card_idx == 5:
        # Ground Shadow Viper with full satin gown
        char_y = int(HEIGHT * 0.08)
    elif card_idx == 6:
        # Syndicate Baron
        char_y = int(HEIGHT * 0.11)
    elif card_idx == 8:
        # Center Mummy Operative on White Car with full headlights, mirrors, bumper
        char_y = int(HEIGHT * 0.055)
    elif card_idx == 9:
        # Winter Duo Operatives with full shoulders and peace sign
        char_y = int(HEIGHT * 0.08)
    elif card_idx == 10:
        # Solar Falcon Striker with complete arms, gloved hands, spiky hair
        char_y = int(HEIGHT * 0.085)
    elif card_idx == 11:
        # Noir Twintail - exact crouching pose from user photo, heels touch down at y ≈ 825 right above banner
        char_y = int(HEIGHT * 0.008)
    elif card_idx == 12:
        # Glacier Godzilla - trench coat and pants anchor deep behind bottom banner
        char_y = int(HEIGHT * 0.075)
    elif card_idx == 13:
        # Cyber Shark Bape hoodie - torso anchors deep behind bottom banner
        char_y = int(HEIGHT * 0.08)
    elif card_idx == 14:
        # Silver Rain umbrella girl - white jersey anchors deep behind bottom banner
        char_y = int(HEIGHT * 0.065)
    elif card_idx == 15:
        # Crimson Demon - horns below stage badge, leather jacket and pants anchor deep behind bottom banner
        char_y = int(HEIGHT * 0.065)
    elif card_idx == 16:
        # Tuxedo Devil - red horns centered below top margin, white gloves prominently above bottom banner
        char_y = int(HEIGHT * 0.02)
        
    # Draw chevrons behind character on card_bg for Card 11 so they do not overlap/obscure her natural hand
    if card_idx == 11:
        chevron_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        chevron_draw = ImageDraw.Draw(chevron_layer)
        draw_chevrons(chevron_draw)
        card_bg.alpha_composite(chevron_layer)

    # Generate rim glow
    if card_idx == 16:
        # Dual rim glow: glowing red aura (#EF4444) for horns and emerald green (#4ADE80) for tuxedo/shoulders
        rim_glow = apply_card16_dual_rim_glow(char_resized)
        card_bg.alpha_composite(rim_glow, (char_x, char_y))
    elif card_idx != 14:
        rim_glow = apply_neon_rim_glow(char_resized, glow_color=(74, 222, 128))
        card_bg.alpha_composite(rim_glow, (char_x, char_y))
        
    # Composite character onto card background
    card_bg.alpha_composite(char_resized, (char_x, char_y))
    
    # 4. Foreground HUD Overlay Layer
    hud_img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    hud_draw = ImageDraw.Draw(hud_img)
    
    # DRAW STACKED CHEVRONS ON TOP OF CHARACTER (Card 11 draws them behind on card_bg to protect her natural hand)
    if card_idx != 11:
        draw_chevrons(hud_draw)

    # -------------------------------------------------------------
    # TACTICAL HUD TELEMETRY MODULE FOR CARD 16 (TUXEDO DEVIL)
    # -------------------------------------------------------------
    if card_idx == 16:
        draw_card16_tactical_hud_module(hud_img, hud_draw, os.path.dirname(cutout_path))
    
    font_rating = get_font(FONT_IMPACT, 82, FONT_AGENCY_BOLD)
    font_stage = get_font(FONT_AGENCY_BOLD, 36, FONT_IMPACT)
    font_name = get_font(FONT_AGENCY_BOLD, 52, FONT_IMPACT)
    font_name_sub = get_font(FONT_AGENCY_BOLD, 22, FONT_IMPACT)
    font_badge = get_font(FONT_AGENCY_BOLD, 20, FONT_IMPACT)
    font_fx_logo = get_font(FONT_AGENCY_BOLD, 38, FONT_IMPACT)
    
    # -------------------------------------------------------------
    # TOP-LEFT TELEMETRY: Rating "95", Roman Numeral "I", PUBG Crest
    # -------------------------------------------------------------
    hud_draw.text((44, 38), str(rating), font=font_rating, fill=(0, 0, 0, 220))
    hud_draw.text((42, 36), str(rating), font=font_rating, fill=(255, 255, 255, 255))
    
    # Stage & Level: Roman numeral "I" (Level 1)
    hud_draw.text((44, 128), "STAGE", font=font_name_sub, fill=(134, 239, 172, 220))
    hud_draw.text((106, 122), "I", font=font_stage, fill=(250, 204, 21, 255))
    
    # Tactical PUBG Level-3 / Operative Crest Badge
    badge_x, badge_y = 42, 168
    badge_w, badge_h = 100, 52
    hud_draw.polygon([
        (badge_x, badge_y + 8),
        (badge_x + 8, badge_y),
        (badge_x + badge_w - 8, badge_y),
        (badge_x + badge_w, badge_y + 8),
        (badge_x + badge_w, badge_y + badge_h - 8),
        (badge_x + badge_w - 8, badge_y + badge_h),
        (badge_x + 8, badge_y + badge_h),
        (badge_x, badge_y + badge_h - 8)
    ], fill=(6, 28, 14, 230), outline=(74, 222, 128, 255), width=2)
    
    hud_draw.text((badge_x + 14, badge_y + 6), "PUBG", font=get_font(FONT_AGENCY_BOLD, 20), fill=(255, 255, 255, 255))
    hud_draw.text((badge_x + 14, badge_y + 26), "ELITE OP", font=get_font(FONT_AGENCY_BOLD, 17), fill=(74, 222, 128, 240))
    
    # -------------------------------------------------------------
    # BOTTOM ANGLED BANNER (Exact eFootball-style name plate)
    # -------------------------------------------------------------
    banner_y1 = int(HEIGHT * 0.815)
    banner_y2 = int(HEIGHT * 0.895)
    
    banner_pts = [
        (32, banner_y1 + 18),
        (WIDTH - 32, banner_y1),
        (WIDTH - 32, banner_y2),
        (32, banner_y2 + 18)
    ]
    hud_draw.polygon(banner_pts, fill=(5, 18, 10, 235))
    hud_draw.line([(32, banner_y1 + 18), (WIDTH - 32, banner_y1)], fill=(74, 222, 128, 255), width=3)
    hud_draw.line([(32, banner_y2 + 18), (WIDTH - 32, banner_y2)], fill=(34, 197, 94, 200), width=2)
    
    # Character Name in bold uppercase
    name_x = 52
    name_y = banner_y1 + 14
    hud_draw.text((name_x + 2, name_y + 2), name, font=font_name, fill=(0, 0, 0, 240))
    hud_draw.text((name_x, name_y), name, font=font_name, fill=(255, 255, 255, 255))
    
    # Subtitle / Class
    sub_y = name_y + 54
    hud_draw.text((name_x, sub_y), sub.upper(), font=font_name_sub, fill=(134, 239, 172, 220))
    
    # Card Type Badge: "STANDART" pill
    pill_w, pill_h = 130, 32
    pill_x = WIDTH - 32 - pill_w - 20
    pill_y = banner_y1 + 16
    hud_draw.polygon([
        (pill_x + 6, pill_y),
        (pill_x + pill_w, pill_y),
        (pill_x + pill_w - 6, pill_y + pill_h),
        (pill_x, pill_y + pill_h)
    ], fill=(74, 222, 128, 40), outline=(74, 222, 128, 255), width=2)
    hud_draw.text((pill_x + 18, pill_y + 4), "STANDART", font=font_badge, fill=(187, 247, 208, 255))
    
    # -------------------------------------------------------------
    # 5-STAR RATING BAR (★★★★★)
    # -------------------------------------------------------------
    stars_y = banner_y2 + 28
    stars_x = 54
    star_spacing = 32
    
    for s in range(5):
        sx = stars_x + s * star_spacing
        sy = stars_y
        r_outer = 12
        r_inner = 5.5
        star_pts = []
        for i in range(10):
            angle = i * math.pi / 5 - math.pi / 2
            r = r_outer if i % 2 == 0 else r_inner
            star_pts.append((sx + r * math.cos(angle), sy + r * math.sin(angle)))
        hud_draw.polygon(star_pts, fill=(250, 204, 21, 255), outline=(0, 0, 0, 200), width=1)
        
    # -------------------------------------------------------------
    # CIRCULAR "FX" ESPORTS LOGO (Bottom Right Corner)
    # Matches the circular eFootball logo on Ronaldo's card
    # -------------------------------------------------------------
    fx_cx = WIDTH - 80
    fx_cy = HEIGHT - 76
    fx_radius = 38
    
    hud_draw.ellipse([fx_cx - fx_radius, fx_cy - fx_radius, fx_cx + fx_radius, fx_cy + fx_radius],
                     fill=(8, 28, 16, 245), outline=(74, 222, 128, 255), width=3)
    hud_draw.ellipse([fx_cx - fx_radius + 4, fx_cy - fx_radius + 4, fx_cx + fx_radius - 4, fx_cy + fx_radius - 4],
                     outline=(250, 204, 21, 200), width=1)
    
    fx_bbox = hud_draw.textbbox((0, 0), "FX", font=font_fx_logo)
    fx_tw = fx_bbox[2] - fx_bbox[0]
    fx_th = fx_bbox[3] - fx_bbox[1]
    hud_draw.text((fx_cx - fx_tw // 2, fx_cy - fx_th // 2 - 2), "FX", font=font_fx_logo, fill=(255, 255, 255, 255))
    
    # -------------------------------------------------------------
    # OUTER NEON GREEN BEVELED FRAME BORDER (Exact eFootball frame)
    # -------------------------------------------------------------
    border_thickness = 10
    outer_pts = [
        (22, 10),
        (WIDTH - 22, 10),
        (WIDTH - 10, 22),
        (WIDTH - 10, HEIGHT - 22),
        (WIDTH - 22, HEIGHT - 10),
        (22, HEIGHT - 10),
        (10, HEIGHT - 22),
        (10, 22)
    ]
    hud_draw.polygon(outer_pts, outline=(34, 197, 94, 255), width=border_thickness)
    
    inner_pts = [
        (28, 18),
        (WIDTH - 28, 18),
        (WIDTH - 18, 28),
        (WIDTH - 18, HEIGHT - 28),
        (WIDTH - 28, HEIGHT - 18),
        (28, HEIGHT - 18),
        (18, HEIGHT - 28),
        (18, 28)
    ]
    hud_draw.polygon(inner_pts, outline=(134, 239, 172, 220), width=2)
    
    hud_draw.polygon([(10, 10), (32, 10), (10, 32)], fill=(74, 222, 128, 255))
    hud_draw.polygon([(WIDTH - 10, 10), (WIDTH - 32, 10), (WIDTH - 10, 32)], fill=(74, 222, 128, 255))
    hud_draw.polygon([(10, HEIGHT - 10), (32, HEIGHT - 10), (10, HEIGHT - 32)], fill=(74, 222, 128, 255))
    hud_draw.polygon([(WIDTH - 10, HEIGHT - 10), (WIDTH - 32, HEIGHT - 10), (WIDTH - 10, HEIGHT - 32)], fill=(74, 222, 128, 255))
    
    final_card = Image.alpha_composite(card_bg, hud_img)
    
    os.makedirs(os.path.dirname(output_png_path), exist_ok=True)
    final_card.save(output_png_path, "PNG", quality=98)
    print(f"-> Successfully saved: {output_png_path}")
    return final_card

def main():
    base_brain = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8"
    cutouts_dir = "c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts"
    dest_frontend = "c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/frontend/public/images/cards"
    
    cards_meta = [
        {
            'id': 1,
            'name': 'RAVEN VALKYRIE',
            'rating': 95,
            'sub': 'TACTICAL OPERATIVE // RAVEN CLAW',
            'code': 'FX-01',
            'cutout': os.path.join(cutouts_dir, 'cutout_01.png')
        },
        {
            'id': 2,
            'name': 'SPIKED VANGUARD',
            'rating': 96,
            'sub': 'HEAVY ASSAULT // GOLDEN HORN',
            'code': 'FX-02',
            'cutout': os.path.join(cutouts_dir, 'cutout_02.png')
        },
        {
            'id': 3,
            'name': 'CRIMSON SHINOBI',
            'rating': 97,
            'sub': 'STEALTH ASSASSIN // SILENT KILL',
            'code': 'FX-03',
            'cutout': os.path.join(cutouts_dir, 'cutout_03.png')
        },
        {
            'id': 4,
            'name': 'PLATINUM PHANTOM',
            'rating': 98,
            'sub': 'NEURAL SNIPER // CRYO MATRIX',
            'code': 'FX-04',
            'cutout': os.path.join(cutouts_dir, 'cutout_04.png')
        },
        {
            'id': 5,
            'name': 'SHADOW VIPER',
            'rating': 99,
            'sub': 'ELITE CYBER-BLADE // SHADOW QUEEN',
            'code': 'FX-05',
            'cutout': os.path.join(cutouts_dir, 'cutout_05.png')
        },
        {
            'id': 6,
            'name': 'SYNDICATE BARON',
            'rating': 95,
            'sub': 'CYBER SYNDICATE // CRIMSON MOB',
            'code': 'FX-06',
            'cutout': os.path.join(cutouts_dir, 'cutout_06.png')
        },
        {
            'id': 7,
            'name': 'YELLOW CAMO STALKER',
            'rating': 96,
            'sub': 'SILENT SENTINEL // GOLDEN SPIKE',
            'code': 'FX-07',
            'cutout': os.path.join(cutouts_dir, 'cutout_07.png')
        },
        {
            'id': 8,
            'name': 'MUMMY APEX RACER',
            'rating': 97,
            'sub': 'WHITE SUPERCAR // APEX DRIFT',
            'code': 'FX-08',
            'cutout': os.path.join(cutouts_dir, 'cutout_08.png')
        },
        {
            'id': 9,
            'name': 'BLIZZARD DUO',
            'rating': 98,
            'sub': 'ARCTIC DUO // FROST BITE',
            'code': 'FX-09',
            'cutout': os.path.join(cutouts_dir, 'cutout_09.png')
        },
        {
            'id': 10,
            'name': 'SOLAR FALCON',
            'rating': 99,
            'sub': 'SOLAR STRIKER // EAGLE TALON',
            'code': 'FX-10',
            'cutout': os.path.join(cutouts_dir, 'cutout_10.png')
        },
        {
            'id': 11,
            'name': 'NOIR TWINTAIL',
            'rating': 95,
            'sub': 'TACTICAL NOIR // VECTOR STRIKE',
            'code': 'FX-11',
            'cutout': os.path.join(cutouts_dir, 'cutout_11.png')
        },
        {
            'id': 12,
            'name': 'GLACIER GODZILLA',
            'rating': 96,
            'sub': 'M416 GLACIER // FROST KING',
            'code': 'FX-12',
            'cutout': os.path.join(cutouts_dir, 'cutout_12.png')
        },
        {
            'id': 13,
            'name': 'CYBER SHARK',
            'rating': 97,
            'sub': 'BAPE TACTICAL // SHARK BITE',
            'code': 'FX-13',
            'cutout': os.path.join(cutouts_dir, 'cutout_13.png')
        },
        {
            'id': 14,
            'name': 'SILVER RAIN',
            'rating': 98,
            'sub': 'CLEAR UMBRELLA // STORM DROP',
            'code': 'FX-14',
            'cutout': os.path.join(cutouts_dir, 'cutout_14.png')
        },
        {
            'id': 15,
            'name': 'CRIMSON DEMON',
            'rating': 99,
            'sub': 'DRAGON M416 // HELLFIRE HUNT',
            'code': 'FX-15',
            'cutout': os.path.join(cutouts_dir, 'cutout_15.png')
        },
        {
            'id': 16,
            'name': 'TUXEDO DEVIL',
            'rating': 99,
            'sub': 'CYBER HITMAN // SUNRISE STRIKE',
            'code': 'FX-16',
            'cutout': os.path.join(cutouts_dir, 'cutout_16.png')
        }
    ]
    
    target_ids = None
    if len(sys.argv) > 1:
        try:
            target_ids = [int(arg) for arg in sys.argv[1:]]
        except ValueError:
            pass

    for c in cards_meta:
        if target_ids is not None and c['id'] not in target_ids:
            continue
            
        out_dest = os.path.join(dest_frontend, f"card_{str(c['id']).zfill(2)}.png")
        out_brain = os.path.join(base_brain, f"card_{str(c['id']).zfill(2)}.png")
        
        if not os.path.exists(c['cutout']):
            print(f"ERROR: Cutout file {c['cutout']} not found!")
            continue
            
        res_card = composite_card(c, c['cutout'], out_dest)
        res_card.save(out_brain, "PNG")
        print(f"-> Also copied to brain artifact: {out_brain}")

if __name__ == "__main__":
    main()
