"""
generate_golden_pubg_cards.py
Generates AAA Studio-Grade Blazing Solar-Gold Sovereign ('GOLD') PUBG Mobile Trading Card:
Card #20: SHADOW AHR1
- Radiant Solar-Gold & Amber-Obsidian Theme ('gold turdagi card, neon yorqin nur taratib turishi kerak')
- Deep bronze-obsidian cosmic base (#080602 -> #1A1204 -> #2E2008) with stacked 3D gold bullion bars and intense radial solar-gold plasma flare (#FACC15, #EAB308, #FEF08A)
- Concentric Golden Holographic Tech Rings & Angle Telemetry Ticks
- High-Voltage Solar-Gold & White-Hot Lightning Arcs & Floating Gold Embers
- High-Definition Character 'SHADOW AHR1' with Ornate Golden Engraved Assault Rifle (M416 / Scar-L)
- Blazing Golden Plasma Rim Glow along hair, armor, and golden rifle silhouette
- 4-Layer Golden Sovereign Plasma Frame + Corner Armor Brackets + Top-Center Apex Crown Crest
- Crisp Blazing Neon Typography via multi-pass Gaussian golden bloom:
  * Top-Left Supreme Rating ('100'), 'GOLD // II', and 'PUBG // GOLD OP' Crest Badge
  * Right-Side Vertical Blazing Typography: 'ELITE AHR1' + 'ELITE AHR1 FX // GOLD'
  * Left-Side 9 Stacked Golden Plasma Chevrons with amber bloom and hot-gold laser edges
  * Bottom Angled Imperial Nameplate with dark obsidian-bronze glass, triple glowing solar-gold borders, 'SHADOW AHR1', and 'ARCTIC APEX S30 // LEVEL-5 MAX'
  * 6-Star Supreme Golden Rating Bar (★★★★★★) with blooming gold halo and white-hot centers
  * Circular 'FX' Supreme Medallion (Bottom Right) with triple concentric laser rings
"""

import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'
import sys
import math
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageChops

WIDTH = 720
HEIGHT = 1020

FONT_DIR = "C:/Windows/Fonts"
FONT_AGENCY_BOLD = os.path.join(FONT_DIR, "AGENCYB.TTF")
FONT_IMPACT = os.path.join(FONT_DIR, "impact.ttf")
FONT_ARIAL_BLACK = os.path.join(FONT_DIR, "ariblk.ttf")

# Golden Sovereign Color Palette Constants
COL_OBSIDIAN_VOID = (8, 6, 2)          # #080602
COL_OBSIDIAN_DEEP = (26, 18, 4)        # #1A1204
COL_OBSIDIAN_BRONZE = (46, 32, 8)      # #2E2008
COL_BURNT_GOLD = (133, 77, 14)         # #854D0E
COL_AMBER_DEEP = (180, 83, 9)          # #B45309
COL_AMBER_GLOW = (217, 119, 6)         # #D97706
COL_LASER_GOLD = (234, 179, 8)         # #EAB308
COL_SOLAR_GOLD = (250, 204, 21)        # #FACC15
COL_HOT_GOLD = (254, 240, 138)         # #FEF08A
COL_WHITE_GOLD = (255, 251, 235)       # #FFFBEB
COL_PURE_WHITE = (255, 255, 255)


def get_font(path, size, fallback=FONT_IMPACT):
    try:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
        elif os.path.exists(fallback):
            return ImageFont.truetype(fallback, size)
    except Exception:
        pass
    return ImageFont.load_default()


def draw_glowing_neon_text(
    canvas, pos, text, font,
    core_color=(255, 251, 235, 255),
    rim_color=(254, 240, 138, 255),
    mid_glow_color=(250, 204, 21, 245),
    outer_bloom_color=(234, 179, 8, 225),
    wide_halo_color=(180, 83, 9, 200),
    shadow_offset=(2, 3),
    outer_radius=14,
    mid_radius=6,
    rim_radius=2,
    stroke_width=0
):
    """Renders blazing solar-gold neon text onto canvas with multi-pass Gaussian bloom."""
    temp_draw = ImageDraw.Draw(canvas)
    bbox = temp_draw.textbbox((0, 0), text, font=font, stroke_width=stroke_width)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]

    pad = int(max(outer_radius * 3.2, 48))
    sub_w = tw + pad * 2
    sub_h = th + pad * 2
    ox = pad - bbox[0]
    oy = pad - bbox[1]

    # Wide atmospheric halo
    wide_layer = Image.new("RGBA", (sub_w, sub_h), (0, 0, 0, 0))
    d_wide = ImageDraw.Draw(wide_layer)
    d_wide.text((ox, oy), text, font=font, fill=wide_halo_color, stroke_width=stroke_width + 6, stroke_fill=wide_halo_color)
    wide_layer = wide_layer.filter(ImageFilter.GaussianBlur(radius=outer_radius * 1.5))

    # Outer bloom layer
    outer_layer = Image.new("RGBA", (sub_w, sub_h), (0, 0, 0, 0))
    d_outer = ImageDraw.Draw(outer_layer)
    d_outer.text((ox, oy), text, font=font, fill=outer_bloom_color, stroke_width=stroke_width + 4, stroke_fill=outer_bloom_color)
    outer_layer = outer_layer.filter(ImageFilter.GaussianBlur(radius=outer_radius))

    # Mid glow layer
    mid_layer = Image.new("RGBA", (sub_w, sub_h), (0, 0, 0, 0))
    d_mid = ImageDraw.Draw(mid_layer)
    d_mid.text((ox, oy), text, font=font, fill=mid_glow_color, stroke_width=stroke_width + 2, stroke_fill=mid_glow_color)
    mid_layer = mid_layer.filter(ImageFilter.GaussianBlur(radius=mid_radius))

    # Tight rim layer
    rim_layer = Image.new("RGBA", (sub_w, sub_h), (0, 0, 0, 0))
    d_rim = ImageDraw.Draw(rim_layer)
    d_rim.text((ox, oy), text, font=font, fill=rim_color, stroke_width=stroke_width + 1, stroke_fill=rim_color)
    rim_layer = rim_layer.filter(ImageFilter.GaussianBlur(radius=rim_radius))

    # Composite layers
    combined = Image.new("RGBA", (sub_w, sub_h), (0, 0, 0, 0))
    combined = Image.alpha_composite(combined, wide_layer)
    combined = Image.alpha_composite(combined, outer_layer)
    combined = Image.alpha_composite(combined, outer_layer)
    combined = Image.alpha_composite(combined, mid_layer)
    combined = Image.alpha_composite(combined, mid_layer)
    combined = Image.alpha_composite(combined, rim_layer)

    # Core text + crisp shadow
    d_core = ImageDraw.Draw(combined)
    if shadow_offset:
        sx, sy = shadow_offset
        d_core.text((ox + sx, oy + sy), text, font=font, fill=(10, 6, 2, 240), stroke_width=stroke_width + 2, stroke_fill=(10, 6, 2, 220))

    d_core.text((ox, oy), text, font=font, fill=core_color, stroke_width=stroke_width, stroke_fill=rim_color)

    paste_x = int(pos[0] - ox)
    paste_y = int(pos[1] - oy)
    canvas.alpha_composite(combined, (paste_x, paste_y))


def draw_glowing_polyline(
    canvas, pts,
    core_color=(255, 251, 235, 255),
    mid_color=(250, 204, 21, 235),
    outer_color=(234, 179, 8, 200),
    core_width=2, mid_width=6, outer_width=12,
    mid_blur=3, outer_blur=8, closed=False
):
    """Draws multi-pass glowing neon laser lines with Gaussian bloom."""
    if closed and pts[0] != pts[-1]:
        pts = list(pts) + [pts[0]]

    # Outer bloom
    layer_outer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d_out = ImageDraw.Draw(layer_outer)
    d_out.line(pts, fill=outer_color, width=outer_width)
    canvas.alpha_composite(layer_outer.filter(ImageFilter.GaussianBlur(radius=outer_blur)))

    # Mid glow
    layer_mid = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d_mid = ImageDraw.Draw(layer_mid)
    d_mid.line(pts, fill=mid_color, width=mid_width)
    canvas.alpha_composite(layer_mid.filter(ImageFilter.GaussianBlur(radius=mid_blur)))

    # Hot core
    d_core = ImageDraw.Draw(canvas)
    d_core.line(pts, fill=core_color, width=core_width)


def generate_lightning_branch(x1, y1, x2, y2, rng, displace=32.0, min_len=10.0):
    dx, dy = x2 - x1, y2 - y1
    dist = math.hypot(dx, dy)
    if dist < min_len:
        return [(x1, y1), (x2, y2)]
    mid_x = (x1 + x2) / 2.0
    mid_y = (y1 + y2) / 2.0
    nx = -dy / dist
    ny = dx / dist
    offset = rng.uniform(-displace, displace)
    mid_x += nx * offset
    mid_y += ny * offset
    left = generate_lightning_branch(x1, y1, mid_x, mid_y, rng, displace * 0.55, min_len)
    right = generate_lightning_branch(mid_x, mid_y, x2, y2, rng, displace * 0.55, min_len)
    return left[:-1] + right


def draw_gold_lightning(canvas, x1, y1, x2, y2, rng, displace=30.0, branch_prob=0.35):
    """Draws high-voltage solar-gold lightning with plasma offshoots."""
    main_pts = generate_lightning_branch(x1, y1, x2, y2, rng, displace=displace, min_len=9.0)
    draw_glowing_polyline(
        canvas, main_pts,
        core_color=(255, 251, 235, 255),
        mid_color=(250, 204, 21, 235),
        outer_color=(217, 119, 6, 185),
        core_width=2, mid_width=5, outer_width=12, mid_blur=3, outer_blur=8
    )
    n_pts = len(main_pts)
    if n_pts > 6:
        for idx in range(2, n_pts - 2, max(2, n_pts // 4)):
            if rng.uniform(0, 1) < branch_prob:
                bx1, by1 = main_pts[idx]
                ang = math.atan2(y2 - y1, x2 - x1) + rng.uniform(-0.85, 0.85)
                blen = rng.uniform(40, 95)
                sub_pts = generate_lightning_branch(
                    bx1, by1, bx1 + math.cos(ang) * blen, by1 + math.sin(ang) * blen,
                    rng, displace=14.0, min_len=8.0
                )
                draw_glowing_polyline(
                    canvas, sub_pts,
                    core_color=(254, 240, 138, 220),
                    mid_color=(234, 179, 8, 170),
                    outer_color=(180, 83, 9, 130),
                    core_width=1, mid_width=3, outer_width=6, mid_blur=2, outer_blur=4
                )


def apply_golden_rim_glow(cutout, intensity=0.98, gold_accent=0.85):
    """Generates a radiant solar-gold plasma rim glow around the character cutout."""
    alpha = cutout.split()[3]
    w, h = cutout.size

    wide_halo = Image.new("RGBA", (w, h), (180, 83, 9, 0))
    wide_halo.putalpha(alpha)
    wide_halo = wide_halo.filter(ImageFilter.GaussianBlur(radius=18))

    outer_bloom = Image.new("RGBA", (w, h), (234, 179, 8, 0))
    outer_bloom.putalpha(alpha)
    outer_bloom = outer_bloom.filter(ImageFilter.GaussianBlur(radius=10))

    mid_glow = Image.new("RGBA", (w, h), (250, 204, 21, 0))
    mid_glow.putalpha(alpha)
    mid_glow = mid_glow.filter(ImageFilter.GaussianBlur(radius=4))

    hot_rim = Image.new("RGBA", (w, h), (254, 240, 138, 0))
    hot_rim.putalpha(alpha)
    hot_rim = hot_rim.filter(ImageFilter.GaussianBlur(radius=1))

    rim_canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    rim_canvas = Image.alpha_composite(rim_canvas, wide_halo)
    rim_canvas = Image.alpha_composite(rim_canvas, outer_bloom)
    rim_canvas = Image.alpha_composite(rim_canvas, mid_glow)
    rim_canvas = Image.alpha_composite(rim_canvas, hot_rim)

    # Multiply by intensity
    if intensity != 1.0:
        r_arr = np.array(rim_canvas, dtype=np.float32)
        r_arr[:, :, 3] = np.clip(r_arr[:, :, 3] * intensity, 0, 255)
        rim_canvas = Image.fromarray(r_arr.astype(np.uint8), mode="RGBA")

    return rim_canvas


def draw_gold_chevrons(hud_img):
    """9 Stacked Golden Plasma Chevrons on the left (x=28..164)."""
    chevron_start_y = int(HEIGHT * 0.76)
    chevron_spacing = 38

    bloom_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    b_draw = ImageDraw.Draw(bloom_layer)
    crisp_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    c_draw = ImageDraw.Draw(crisp_layer)

    for i in range(9):
        cy = chevron_start_y - i * chevron_spacing
        alpha = int(120 + i * 15)
        pts = [(28, cy + 18), (96, cy), (164, cy + 18), (164, cy + 28), (96, cy + 10), (28, cy + 28)]
        b_draw.polygon(pts, fill=(234, 179, 8, int(alpha * 0.80)))
        b_draw.line([(28, cy + 18), (96, cy), (164, cy + 18)], fill=(250, 204, 21, alpha), width=7)

        c_draw.polygon(pts, fill=(46, 32, 8, int(alpha * 0.75)))
        top_col = (255, 251, 235, min(255, alpha + 30)) if i % 2 == 0 else (254, 240, 138, min(255, alpha + 30))
        c_draw.line([(28, cy + 18), (96, cy), (164, cy + 18)], fill=top_col, width=3)
        c_draw.line([(28, cy + 28), (96, cy + 10), (164, cy + 28)], fill=(234, 179, 8, int(alpha * 0.90)), width=2)

    hud_img.alpha_composite(bloom_layer.filter(ImageFilter.GaussianBlur(radius=8)))
    hud_img.alpha_composite(bloom_layer.filter(ImageFilter.GaussianBlur(radius=3)))
    hud_img.alpha_composite(crisp_layer)


def draw_gold_6_stars(hud_img, stars_x, stars_y, star_spacing=27):
    """Draws 6 pristine 5-pointed golden stars (★★★★★★) with white-hot centers."""
    def get_star_pts(cx, cy, r_outer, r_inner):
        pts = []
        for i in range(10):
            r = r_outer if i % 2 == 0 else r_inner
            ang = -math.pi / 2 + i * math.pi / 5
            pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
        return pts

    star_bloom = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    sb_draw = ImageDraw.Draw(star_bloom)
    for s_idx in range(6):
        cx = stars_x + s_idx * star_spacing
        pts_b = get_star_pts(cx, stars_y, 14, 6)
        sb_draw.polygon(pts_b, fill=(250, 204, 21, 240))
    hud_img.alpha_composite(star_bloom.filter(ImageFilter.GaussianBlur(radius=6)))
    hud_img.alpha_composite(star_bloom.filter(ImageFilter.GaussianBlur(radius=2)))

    hud_draw = ImageDraw.Draw(hud_img)
    for s_idx in range(6):
        cx = stars_x + s_idx * star_spacing
        pts_star = get_star_pts(cx, stars_y, 11, 4.5)
        hud_draw.polygon(pts_star, fill=(254, 240, 138, 255), outline=(234, 179, 8, 255))
        pts_core = get_star_pts(cx, stars_y, 5, 2.2)
        hud_draw.polygon(pts_core, fill=(255, 255, 255, 255))


def draw_gold_imperial_frame(hud_img):
    """4-Layer Golden Sovereign Plasma Frame with chamfered inner corners and Apex Crown Crest."""
    # Outer thin guide line
    draw_glowing_polyline(
        hud_img, [(12, 12), (WIDTH - 12, 12), (WIDTH - 12, HEIGHT - 12), (12, HEIGHT - 12)],
        core_color=(254, 240, 138, 210), mid_color=(234, 179, 8, 160), outer_color=(180, 83, 9, 110),
        core_width=1, mid_width=3, outer_width=6, mid_blur=2, outer_blur=5, closed=True
    )

    # Main structural chassis (20px in)
    draw_glowing_polyline(
        hud_img, [(20, 20), (WIDTH - 20, 20), (WIDTH - 20, HEIGHT - 20), (20, HEIGHT - 20)],
        core_color=(255, 251, 235, 255), mid_color=(250, 204, 21, 250), outer_color=(217, 119, 6, 215),
        core_width=3, mid_width=8, outer_width=16, mid_blur=4, outer_blur=10, closed=True
    )

    # Inner chamfered frame with 18px 45-degree chamfers
    ch = 18
    ch_pts = [
        (28 + ch, 28), (WIDTH - 28 - ch, 28),
        (WIDTH - 28, 28 + ch), (WIDTH - 28, HEIGHT - 28 - ch),
        (WIDTH - 28 - ch, HEIGHT - 28), (28 + ch, HEIGHT - 28),
        (28, HEIGHT - 28 - ch), (28, 28 + ch)
    ]
    draw_glowing_polyline(
        hud_img, ch_pts,
        core_color=(254, 240, 138, 240), mid_color=(234, 179, 8, 200), outer_color=(180, 83, 9, 140),
        core_width=2, mid_width=5, outer_width=10, mid_blur=2, outer_blur=6, closed=True
    )

    # 4 Corner Armor Brackets
    hud_draw = ImageDraw.Draw(hud_img)
    corners = [(20, 20), (WIDTH - 20, 20), (WIDTH - 20, HEIGHT - 20), (20, HEIGHT - 20)]
    for cx, cy in corners:
        sx = 1 if cx < WIDTH // 2 else -1
        sy = 1 if cy < HEIGHT // 2 else -1
        b_pts = [(cx, cy), (cx + sx * 28, cy), (cx + sx * 28, cy + sy * 8), (cx + sx * 8, cy + sy * 28), (cx, cy + sy * 28)]
        hud_draw.polygon(b_pts, fill=(26, 18, 4, 250), outline=(250, 204, 21, 255))
        d_cx, d_cy = cx + sx * 10, cy + sy * 10
        diamond_pts = [(d_cx, d_cy - 4), (d_cx + 4, d_cy), (d_cx, d_cy + 4), (d_cx - 4, d_cy)]
        hud_draw.polygon(diamond_pts, fill=(255, 251, 235, 255), outline=(254, 240, 138, 255))

    # Top-Center Sovereign Apex Crown Crest
    crest_cx, crest_cy = WIDTH // 2, 20
    crest_diamond = [
        (crest_cx, crest_cy - 12),
        (crest_cx + 14, crest_cy),
        (crest_cx, crest_cy + 12),
        (crest_cx - 14, crest_cy)
    ]
    hud_draw.polygon(crest_diamond, fill=(26, 18, 4, 250), outline=(250, 204, 21, 255))
    hud_draw.polygon([
        (crest_cx, crest_cy - 7),
        (crest_cx + 7, crest_cy),
        (crest_cx, crest_cy + 7),
        (crest_cx - 7, crest_cy)
    ], fill=(255, 251, 235, 255))


def create_golden_pubg_background(cutouts_dir):
    """Creates the deep cosmic bronze-obsidian background with stacked gold bullion bars, tech rings, and lightning."""
    bg_img = Image.new("RGBA", (WIDTH, HEIGHT), (8, 6, 2, 255))
    bg_draw = ImageDraw.Draw(bg_img)

    # 1. Gradient from #080602 to #1A1204 to #2E2008
    for y in range(HEIGHT):
        ratio = y / float(HEIGHT)
        r = int(8 + (38 - 8) * (ratio ** 1.3))
        g = int(6 + (26 - 6) * (ratio ** 1.3))
        b = int(2 + (8 - 2) * (ratio ** 1.3))
        bg_draw.line([(0, y), (WIDTH, y)], fill=(r, g, b, 255))

    # 2. Check for extracted background bg_20_gold.png
    bg_custom_path = os.path.join(cutouts_dir, "bg_20_gold.png")
    if os.path.exists(bg_custom_path):
        c_bg = Image.open(bg_custom_path).convert("RGBA").resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
        c_bg = ImageEnhance.Contrast(c_bg).enhance(1.20)
        c_bg = ImageEnhance.Brightness(c_bg).enhance(1.08)
        bg_img.alpha_composite(c_bg)

    # 3. Radial Solar-Gold Plasma Core Flare behind character head/chest
    flare = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    f_draw = ImageDraw.Draw(flare)
    fc_x, fc_y = WIDTH // 2, int(HEIGHT * 0.38)
    for r in range(260, 0, -8):
        alpha = int(95 * (1.0 - (r / 260.0) ** 1.5))
        f_draw.ellipse([fc_x - r, fc_y - r, fc_x + r, fc_y + r], fill=(234, 179, 8, alpha))
    for r in range(120, 0, -6):
        alpha = int(140 * (1.0 - (r / 120.0) ** 1.4))
        f_draw.ellipse([fc_x - r, fc_y - r, fc_x + r, fc_y + r], fill=(250, 204, 21, alpha))
    bg_img.alpha_composite(flare.filter(ImageFilter.GaussianBlur(radius=18)))

    # 4. Concentric Golden Holographic Tech Rings & Angle Telemetry
    tech_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    t_draw = ImageDraw.Draw(tech_layer)
    ring_r1, ring_r2 = 185, 235
    t_draw.ellipse([fc_x - ring_r1, fc_y - ring_r1, fc_x + ring_r1, fc_y + ring_r1], outline=(250, 204, 21, 140), width=2)
    t_draw.ellipse([fc_x - ring_r2, fc_y - ring_r2, fc_x + ring_r2, fc_y + ring_r2], outline=(234, 179, 8, 90), width=1)
    # Radial tick marks
    for deg in range(0, 360, 15):
        rad = math.radians(deg)
        r_in = ring_r1 - (6 if deg % 45 == 0 else 3)
        r_out = ring_r1 + (6 if deg % 45 == 0 else 3)
        t_draw.line([(fc_x + r_in * math.cos(rad), fc_y + r_in * math.sin(rad)), (fc_x + r_out * math.cos(rad), fc_y + r_out * math.sin(rad))], fill=(254, 240, 138, 180), width=1)
    bg_img.alpha_composite(tech_layer)

    # 5. High-Voltage Solar-Gold Lightning Bolts
    rng = random.Random(20261027)
    draw_gold_lightning(bg_img, 65, 80, 220, 260, rng, displace=28.0)
    draw_gold_lightning(bg_img, WIDTH - 80, 95, WIDTH - 220, 275, rng, displace=30.0)
    draw_gold_lightning(bg_img, WIDTH - 60, 420, WIDTH - 190, 560, rng, displace=25.0)

    # 6. Floating Golden Spark Particles / Embers
    dust_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    d_draw = ImageDraw.Draw(dust_layer)
    for _ in range(85):
        px = rng.randint(40, WIDTH - 40)
        py = rng.randint(50, int(HEIGHT * 0.85))
        pr = rng.uniform(1.2, 3.8)
        p_alpha = rng.randint(110, 240)
        p_col = (255, 251, 235, p_alpha) if rng.random() < 0.3 else (250, 204, 21, p_alpha)
        d_draw.ellipse([px - pr, py - pr, px + pr, py + pr], fill=p_col)
    bg_img.alpha_composite(dust_layer.filter(ImageFilter.GaussianBlur(radius=1.2)))

    return bg_img


def composite_golden_card(cutout_path, output_png_path=None):
    """Composites the complete 720x1020 Golden Sovereign Card #20 (SHADOW AHR1)."""
    cutouts_dir = os.path.dirname(cutout_path) if cutout_path else "cutouts"
    print("=== Compositing GOLDEN SOVEREIGN PUBG Card #20: SHADOW AHR1 (Rating 100) ===")

    card_bg = create_golden_pubg_background(cutouts_dir)

    # 2. Composite Character Cutout
    if cutout_path and os.path.exists(cutout_path):
        char_cutout = Image.open(cutout_path).convert("RGBA")
        cbbox = char_cutout.getbbox()
        if cbbox:
            char_cutout = char_cutout.crop(cbbox)
        cw, ch = char_cutout.size

        # Fit character to card height (target_h ~ 830, char_y ~ 75)
        target_h = 790
        scale = target_h / float(ch)
        new_w, new_h = int(cw * scale), target_h
        char_x, char_y = (WIDTH - new_w) // 2 + 2, 68
        char_resized = char_cutout.resize((new_w, new_h), Image.Resampling.LANCZOS)
        char_resized = ImageEnhance.Contrast(char_resized).enhance(1.16)
        char_resized = ImageEnhance.Sharpness(char_resized).enhance(1.24)

        # Apply glowing rim glow
        rim_glow = apply_golden_rim_glow(char_resized, intensity=0.98, gold_accent=0.85)
        card_bg.alpha_composite(rim_glow, (char_x, char_y))
        card_bg.alpha_composite(char_resized, (char_x, char_y))

    # 3. Foreground HUD Layer
    hud_img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))

    # 3a. 9 Stacked Golden Plasma Chevrons
    draw_gold_chevrons(hud_img)

    # 3b. Right-Side Vertical Blazing Neon Typography (Rotated 90 degrees)
    vert_w, vert_h = HEIGHT, 240
    vert_text_img = Image.new("RGBA", (vert_w, vert_h), (0, 0, 0, 0))
    font_vert_large = get_font(FONT_AGENCY_BOLD, 64, FONT_IMPACT)
    font_vert_small = get_font(FONT_AGENCY_BOLD, 28, FONT_IMPACT)

    draw_glowing_neon_text(
        vert_text_img, (230, 24), "ELITE AHR1", font_vert_large,
        core_color=(255, 251, 235, 250), rim_color=(254, 240, 138, 255),
        mid_glow_color=(250, 204, 21, 240), outer_bloom_color=(234, 179, 8, 210),
        wide_halo_color=(180, 83, 9, 180), shadow_offset=(2, 2),
        outer_radius=13, mid_radius=5, rim_radius=2
    )
    draw_glowing_neon_text(
        vert_text_img, (232, 102), "ELITE AHR1 FX // GOLD", font_vert_small,
        core_color=(254, 240, 138, 245), rim_color=(250, 204, 21, 245),
        mid_glow_color=(234, 179, 8, 220), outer_bloom_color=(180, 83, 9, 185),
        wide_halo_color=(133, 77, 14, 160), shadow_offset=(1, 2),
        outer_radius=9, mid_radius=4, rim_radius=1
    )
    hud_img.alpha_composite(vert_text_img.rotate(90, expand=True), (WIDTH - 170, 0))

    # Fonts for Top & Bottom
    font_rating = get_font(FONT_IMPACT, 80, FONT_AGENCY_BOLD)
    font_stage_lbl = get_font(FONT_AGENCY_BOLD, 24, FONT_IMPACT)
    font_stage_num = get_font(FONT_AGENCY_BOLD, 36, FONT_IMPACT)
    font_name = get_font(FONT_AGENCY_BOLD, 52, FONT_IMPACT)
    font_name_sub = get_font(FONT_AGENCY_BOLD, 22, FONT_IMPACT)
    font_badge = get_font(FONT_AGENCY_BOLD, 20, FONT_IMPACT)
    font_fx_logo = get_font(FONT_AGENCY_BOLD, 38, FONT_IMPACT)

    # 3c. Top-Left Rating "100" + "GOLD // II" + "PUBG GOLD OP"
    draw_glowing_neon_text(
        hud_img, (46, 36), "100", font_rating,
        core_color=(255, 255, 255, 255), rim_color=(254, 240, 138, 255),
        mid_glow_color=(250, 204, 21, 250), outer_bloom_color=(234, 179, 8, 230),
        wide_halo_color=(180, 83, 9, 210), shadow_offset=(3, 3),
        outer_radius=15, mid_radius=6, rim_radius=2
    )
    draw_glowing_neon_text(
        hud_img, (48, 122), "GOLD", font_stage_lbl,
        core_color=(254, 240, 138, 245), rim_color=(250, 204, 21, 240),
        mid_glow_color=(234, 179, 8, 210), outer_bloom_color=(180, 83, 9, 175),
        wide_halo_color=(133, 77, 14, 150), shadow_offset=(1, 2),
        outer_radius=9, mid_radius=4, rim_radius=1
    )
    draw_glowing_neon_text(
        hud_img, (102, 113), "||", font_stage_num,
        core_color=(255, 255, 255, 255), rim_color=(254, 240, 138, 255),
        mid_glow_color=(250, 204, 21, 250), outer_bloom_color=(234, 179, 8, 220),
        wide_halo_color=(180, 83, 9, 180), shadow_offset=(1, 2),
        outer_radius=10, mid_radius=4, rim_radius=1
    )

    # Chamfered Crest Badge "PUBG" / "GOLD OP"
    badge_x, badge_y, badge_w, badge_h = 46, 160, 126, 48
    b_pts = [
        (badge_x + 9, badge_y), (badge_x + badge_w - 9, badge_y),
        (badge_x + badge_w, badge_y + 9), (badge_x + badge_w, badge_y + badge_h - 9),
        (badge_x + badge_w - 9, badge_y + badge_h), (badge_x + 9, badge_y + badge_h),
        (badge_x, badge_y + badge_h - 9), (badge_x, badge_y + 9)
    ]
    hud_draw = ImageDraw.Draw(hud_img)
    hud_draw.polygon(b_pts, fill=(26, 18, 4, 240))
    draw_glowing_polyline(
        hud_img, b_pts,
        core_color=(254, 240, 138, 250), mid_color=(250, 204, 21, 235), outer_color=(217, 119, 6, 190),
        core_width=2, mid_width=5, outer_width=10, mid_blur=3, outer_blur=7, closed=True
    )
    draw_glowing_neon_text(
        hud_img, (badge_x + 12, badge_y + 4), "PUBG", get_font(FONT_AGENCY_BOLD, 20),
        core_color=(255, 255, 255, 255), rim_color=(254, 240, 138, 245),
        mid_glow_color=(250, 204, 21, 215), outer_bloom_color=(217, 119, 6, 175),
        wide_halo_color=(180, 83, 9, 150), shadow_offset=(1, 2),
        outer_radius=7, mid_radius=3, rim_radius=1
    )
    draw_glowing_neon_text(
        hud_img, (badge_x + 12, badge_y + 26), "GOLD OP", get_font(FONT_AGENCY_BOLD, 17),
        core_color=(254, 240, 138, 255), rim_color=(250, 204, 21, 250),
        mid_glow_color=(234, 179, 8, 225), outer_bloom_color=(180, 83, 9, 185),
        wide_halo_color=(133, 77, 14, 150), shadow_offset=(1, 2),
        outer_radius=8, mid_radius=3, rim_radius=1
    )

    # 3d. Bottom Angled Imperial Nameplate
    banner_y1 = int(HEIGHT * 0.815)
    banner_y2 = int(HEIGHT * 0.895)
    banner_pts = [(32, banner_y1 + 18), (WIDTH - 32, banner_y1), (WIDTH - 32, banner_y2), (32, banner_y2 + 18)]
    hud_draw.polygon(banner_pts, fill=(26, 18, 4, 245))
    hud_draw.polygon([(180, banner_y1 + 14), (265, banner_y1 + 12), (225, banner_y2 + 13), (140, banner_y2 + 15)], fill=(250, 204, 21, 35))

    # Triple glowing solar-gold laser borders
    draw_glowing_polyline(
        hud_img, [(32, banner_y1 + 18), (WIDTH - 32, banner_y1)],
        core_color=(255, 251, 235, 255), mid_color=(250, 204, 21, 250), outer_color=(217, 119, 6, 215),
        core_width=3, mid_width=8, outer_width=16, mid_blur=4, outer_blur=10
    )
    draw_glowing_polyline(
        hud_img, [(32, banner_y1 + 23), (WIDTH - 32, banner_y1 + 5)],
        core_color=(254, 240, 138, 215), mid_color=(234, 179, 8, 165), outer_color=(180, 83, 9, 115),
        core_width=1, mid_width=3, outer_width=6, mid_blur=2, outer_blur=5
    )
    draw_glowing_polyline(
        hud_img, [(32, banner_y2 + 18), (WIDTH - 32, banner_y2)],
        core_color=(254, 240, 138, 250), mid_color=(250, 204, 21, 235), outer_color=(217, 119, 6, 200),
        core_width=2, mid_width=6, outer_width=14, mid_blur=3, outer_blur=8
    )

    name_x, name_y = 52, banner_y1 + 13
    draw_glowing_neon_text(
        hud_img, (name_x, name_y), "SHADOW AHR1", font_name,
        core_color=(255, 255, 255, 255), rim_color=(254, 240, 138, 255),
        mid_glow_color=(250, 204, 21, 250), outer_bloom_color=(234, 179, 8, 230),
        wide_halo_color=(180, 83, 9, 210), shadow_offset=(2, 3),
        outer_radius=14, mid_radius=6, rim_radius=2
    )
    draw_glowing_neon_text(
        hud_img, (name_x, name_y + 55), "ARCTIC APEX S30 // LEVEL-5 MAX", font_name_sub,
        core_color=(254, 240, 138, 255), rim_color=(250, 204, 21, 245),
        mid_glow_color=(234, 179, 8, 225), outer_bloom_color=(180, 83, 9, 195),
        wide_halo_color=(133, 77, 14, 160), shadow_offset=(2, 2),
        outer_radius=10, mid_radius=4, rim_radius=1
    )

    # 'GOLD' Rarity Pill Badge (Top Right of Banner)
    pill_w, pill_h = 96, 32
    pill_x, pill_y = WIDTH - 32 - pill_w - 20, banner_y1 + 16
    pill_pts = [(pill_x + 8, pill_y), (pill_x + pill_w, pill_y), (pill_x + pill_w - 8, pill_y + pill_h), (pill_x, pill_y + pill_h)]
    hud_draw.polygon(pill_pts, fill=(46, 32, 8, 230))
    draw_glowing_polyline(
        hud_img, pill_pts,
        core_color=(254, 240, 138, 255), mid_color=(250, 204, 21, 240), outer_color=(217, 119, 6, 200),
        core_width=2, mid_width=5, outer_width=10, mid_blur=3, outer_blur=7, closed=True
    )
    font_pill_gold = get_font(FONT_AGENCY_BOLD, 22, FONT_IMPACT)
    ebbox = hud_draw.textbbox((0, 0), "GOLD", font=font_pill_gold)
    etx = pill_x + (pill_w - (ebbox[2] - ebbox[0])) // 2
    ety = pill_y + (pill_h - (ebbox[3] - ebbox[1])) // 2 - 2
    draw_glowing_neon_text(
        hud_img, (etx, ety), "GOLD", font_pill_gold,
        core_color=(255, 255, 255, 255), rim_color=(254, 240, 138, 255),
        mid_glow_color=(250, 204, 21, 245), outer_bloom_color=(234, 179, 8, 220),
        wide_halo_color=(180, 83, 9, 180), shadow_offset=(1, 2),
        outer_radius=9, mid_radius=4, rim_radius=1
    )

    # 3e. 6-Star Supreme Golden Rating Bar (★★★★★★)
    draw_gold_6_stars(hud_img, 54, banner_y2 + 28, star_spacing=27)

    # 3f. Circular 'FX' Supreme Medallion (Bottom Right)
    fx_cx, fx_cy, fx_r = WIDTH - 80, HEIGHT - 76, 39
    med_bloom = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    mb_draw = ImageDraw.Draw(med_bloom)
    mb_draw.ellipse([fx_cx - fx_r - 4, fx_cy - fx_r - 4, fx_cx + fx_r + 4, fx_cy + fx_r + 4], outline=(217, 119, 6, 240), width=10)
    mb_draw.ellipse([fx_cx - fx_r, fx_cy - fx_r, fx_cx + fx_r, fx_cy + fx_r], outline=(250, 204, 21, 255), width=5)
    hud_img.alpha_composite(med_bloom.filter(ImageFilter.GaussianBlur(radius=9)))
    hud_img.alpha_composite(med_bloom.filter(ImageFilter.GaussianBlur(radius=3)))

    hud_draw = ImageDraw.Draw(hud_img)
    hud_draw.ellipse([fx_cx - fx_r, fx_cy - fx_r, fx_cx + fx_r, fx_cy + fx_r], fill=(26, 18, 4, 250), outline=(254, 240, 138, 255), width=3)
    hud_draw.ellipse([fx_cx - fx_r + 5, fx_cy - fx_r + 5, fx_cx + fx_r - 5, fx_cy + fx_r - 5], outline=(250, 204, 21, 230), width=1)
    hud_draw.ellipse([fx_cx - fx_r + 8, fx_cy - fx_r + 8, fx_cx + fx_r - 8, fx_cy + fx_r - 8], outline=(234, 179, 8, 205), width=1)

    fx_bbox = hud_draw.textbbox((0, 0), "FX", font=font_fx_logo)
    draw_glowing_neon_text(
        hud_img, (fx_cx - (fx_bbox[2] - fx_bbox[0]) // 2, fx_cy - (fx_bbox[3] - fx_bbox[1]) // 2 - 2), "FX", font_fx_logo,
        core_color=(255, 255, 255, 255), rim_color=(254, 240, 138, 255),
        mid_glow_color=(250, 204, 21, 250), outer_bloom_color=(234, 179, 8, 225),
        wide_halo_color=(180, 83, 9, 200), shadow_offset=(2, 2),
        outer_radius=11, mid_radius=5, rim_radius=2
    )

    # 3g. 4-Layer Golden Imperial Frame
    draw_gold_imperial_frame(hud_img)

    final_card = Image.alpha_composite(card_bg, hud_img)
    if output_png_path:
        os.makedirs(os.path.dirname(output_png_path), exist_ok=True)
        final_card.save(output_png_path, "PNG", quality=98)
        print(f"-> Successfully saved Golden card: {output_png_path}")
    return final_card


def main():
    base_brain = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8"
    cutouts_dir = "c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts"
    dest_frontend = "c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/frontend/public/images/cards"

    cutout_path = os.path.join(cutouts_dir, "cutout_20.png")
    out_dest = os.path.join(dest_frontend, "card_20.png")
    out_brain = os.path.join(base_brain, "card_20.png")

    res_card = composite_golden_card(cutout_path, out_dest)
    if os.path.exists(base_brain):
        res_card.save(out_brain, "PNG")
        print(f"-> Also copied to brain artifact: {out_brain}")


if __name__ == "__main__":
    main()
