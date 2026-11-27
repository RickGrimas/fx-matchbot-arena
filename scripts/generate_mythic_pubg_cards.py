"""
generate_mythic_pubg_cards.py
Generates AAA Blazing Neon Purple Mythic ('MIFIK') PUBG Mobile Trading Cards (Cards 17 to 19):
- Blazing Neon Purple / Violet / Magenta Color Theme ('yonuvchi neon siyohrang rangda bo'ladi')
- Deep cosmic void-violet background base (#080212 to #190630) with intense radial neon violet/magenta plasma core (#7E22CE, #A855F7, #D946EF, #F0ABFC)
- Same Structural Family as Standard Cards, BUT Visibly Superior, More Radiant & Fiery Neon:
  * Upgraded Double/Triple Blazing Neon Plasma Frame with multi-pass Gaussian neon bloom, corner plasma energy nodes/lightning brackets, and hexagonal circuit energy traces
  * High-voltage electric purple/magenta lightning arcs & plasma veins
  * Blazing Glowing Typography ('yozuvlar ham yonuvchi bo'lishi kerak') via draw_glowing_neon_text(...)
  * Top-left Rating ('100'), 'MYTHIC // II' stage, and 'PUBG // MYTHIC OP' crest badge with glowing border & text
  * Right-side Vertical Neon Typography: 'MYTHIC SOVEREIGN' + 'FX TDM APEX ARENA // MIFIK' with neon bloom
  * Bottom Angled Mythic Nameplate with obsidian-violet glass, double glowing laser borders, glowing Character Name, glowing Subtitle, and blazing 'MIFIK' Rarity Pill Badge
  * Upgraded 6-Star Mythic Rating Bar (★★★★★★) with neon magenta-violet aura and white-gold hot centers
  * Upgraded Circular 'FX' Mythic Medallion with outer neon halo ring, dual concentric glowing rings, and glowing 'FX' monogram
  * Upgraded Left-Side Stacked Neon Chevrons (9 chevrons) with Gaussian neon purple/magenta bloom + bright #F5D0FE laser edges
- Card-Specific Atmospheric Background & Decorative Elements Support for Card 17, Card 18, and Card 19
"""

import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'
import sys
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageChops

# Card Dimensions (720x1020, exact structural match to Standard cards)
WIDTH = 720
HEIGHT = 1020

# Fonts from Windows
FONT_DIR = "C:/Windows/Fonts"
FONT_AGENCY_BOLD = os.path.join(FONT_DIR, "AGENCYB.TTF")
FONT_IMPACT = os.path.join(FONT_DIR, "impact.ttf")
FONT_ARIAL_BLACK = os.path.join(FONT_DIR, "ariblk.ttf")
FONT_SEGOE_BOLD = os.path.join(FONT_DIR, "segoeuib.ttf")

# Mythic Color Palette Constants
COL_VOID_DARK = (8, 2, 18)          # #080212
COL_VOID_DEEP = (25, 6, 48)         # #190630
COL_PURPLE_DEEP = (126, 34, 206)    # #7E22CE
COL_PURPLE_BLOOM = (147, 51, 234)   # #9333EA
COL_NEON_VIOLET = (168, 85, 247)    # #A855F7
COL_NEON_MAGENTA = (217, 70, 239)   # #D946EF
COL_HOT_PINK_LAV = (240, 171, 252)  # #F0ABFC
COL_LASER_CORE = (245, 208, 254)    # #F5D0FE
COL_WHITE_HOT = (250, 245, 255)     # #FAF5FF
COL_GOLD_CORE = (254, 240, 138)     # #FEF08A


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
    canvas,
    pos,
    text,
    font,
    core_color=(250, 245, 255, 255),
    rim_color=(240, 171, 252, 255),
    mid_glow_color=(217, 70, 239, 235),
    outer_bloom_color=(147, 51, 234, 210),
    shadow_offset=(2, 3),
    outer_radius=14,
    mid_radius=6,
    rim_radius=2,
    stroke_width=0
):
    """
    Renders blazing neon text ('yozuvlar ham yonuvchi bo'lishi kerak') onto `canvas` (RGBA Image)
    using multi-pass Gaussian blur layers:
      - radius=14 outer #9333EA bloom
      - radius=6 mid #D946EF magenta-violet glow
      - radius=2 #F0ABFC tight neon rim
      - subtle dark drop shadow for crisp readability
      - #FFFFFF / #FAF5FF hot core
    Uses a padded bounding sub-canvas for fast, high-precision compositing.
    """
    temp_draw = ImageDraw.Draw(canvas)
    bbox = temp_draw.textbbox((0, 0), text, font=font, stroke_width=stroke_width)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]

    pad = int(max(outer_radius * 3.2, 48))
    sub_w = tw + pad * 2
    sub_h = th + pad * 2

    ox = pad - bbox[0]
    oy = pad - bbox[1]

    # 0. Wide Atmospheric Plasma Halo Layer (radius=outer_radius * 1.5, #A855F7)
    wide_layer = Image.new("RGBA", (sub_w, sub_h), (0, 0, 0, 0))
    d_wide = ImageDraw.Draw(wide_layer)
    d_wide.text((ox, oy), text, font=font, fill=(168, 85, 247, 225), stroke_width=stroke_width + 6, stroke_fill=(147, 51, 234, 225))
    wide_layer = wide_layer.filter(ImageFilter.GaussianBlur(radius=outer_radius * 1.45))

    # 1. Outer Bloom Layer (radius=14, #9333EA / #A855F7)
    outer_layer = Image.new("RGBA", (sub_w, sub_h), (0, 0, 0, 0))
    d_outer = ImageDraw.Draw(outer_layer)
    d_outer.text((ox, oy), text, font=font, fill=outer_bloom_color, stroke_width=stroke_width + 5, stroke_fill=outer_bloom_color)
    outer_layer = outer_layer.filter(ImageFilter.GaussianBlur(radius=outer_radius))

    # 2. Mid Glow Layer (radius=6, #D946EF)
    mid_layer = Image.new("RGBA", (sub_w, sub_h), (0, 0, 0, 0))
    d_mid = ImageDraw.Draw(mid_layer)
    d_mid.text((ox, oy), text, font=font, fill=mid_glow_color, stroke_width=stroke_width + 3, stroke_fill=mid_glow_color)
    mid_layer = mid_layer.filter(ImageFilter.GaussianBlur(radius=mid_radius))

    # 3. Tight Neon Rim Layer (radius=2, #F0ABFC)
    rim_layer = Image.new("RGBA", (sub_w, sub_h), (0, 0, 0, 0))
    d_rim = ImageDraw.Draw(rim_layer)
    d_rim.text((ox, oy), text, font=font, fill=rim_color, stroke_width=stroke_width + 2, stroke_fill=rim_color)
    rim_layer = rim_layer.filter(ImageFilter.GaussianBlur(radius=rim_radius))

    # Combine glow passes (multi-stacking wide, outer & mid for blazing neon purple/magenta intensity)
    combined = Image.new("RGBA", (sub_w, sub_h), (0, 0, 0, 0))
    combined = Image.alpha_composite(combined, wide_layer)
    combined = Image.alpha_composite(combined, outer_layer)
    combined = Image.alpha_composite(combined, outer_layer)
    combined = Image.alpha_composite(combined, mid_layer)
    combined = Image.alpha_composite(combined, mid_layer)
    combined = Image.alpha_composite(combined, rim_layer)

    # 4. Crisp Dark Violet-Black Drop Shadow + Neon Magenta-Lavender Inner Rim + Hot Core
    d_core = ImageDraw.Draw(combined)
    if shadow_offset:
        sx, sy = shadow_offset
        d_core.text((ox + sx, oy + sy), text, font=font, fill=(10, 2, 20, 240), stroke_width=stroke_width + 2, stroke_fill=(10, 2, 20, 225))

    # Outer 1px neon magenta stroke around letterforms so every glyph has a fiery neon contour
    d_core.text(
        (ox, oy),
        text,
        font=font,
        fill=rim_color,
        stroke_width=stroke_width + 1,
        stroke_fill=(217, 70, 239, 250)
    )

    d_core.text(
        (ox, oy),
        text,
        font=font,
        fill=core_color,
        stroke_width=stroke_width,
        stroke_fill=rim_color
    )

    paste_x = int(pos[0] - ox)
    paste_y = int(pos[1] - oy)
    canvas.alpha_composite(combined, (paste_x, paste_y))


def draw_glowing_polyline(
    canvas,
    pts,
    core_color=(245, 208, 254, 255),
    mid_color=(217, 70, 239, 220),
    outer_color=(168, 85, 247, 180),
    core_width=2,
    mid_width=6,
    outer_width=12,
    mid_blur=4,
    outer_blur=10,
    closed=False
):
    """
    Renders a multi-pass glowing neon laser line or polygon onto an existing layer or returns a composited layer.
    """
    if closed and pts[0] != pts[-1]:
        pts = list(pts) + [pts[0]]

    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    pad = int(outer_blur * 3 + outer_width + 12)
    min_x = max(0, int(min(xs) - pad))
    min_y = max(0, int(min(ys) - pad))
    max_x = min(canvas.width, int(max(xs) + pad))
    max_y = min(canvas.height, int(max(ys) + pad))

    sub_w = max(1, max_x - min_x)
    sub_h = max(1, max_y - min_y)
    local_pts = [(p[0] - min_x, p[1] - min_y) for p in pts]

    outer_img = Image.new("RGBA", (sub_w, sub_h), (0, 0, 0, 0))
    ImageDraw.Draw(outer_img).line(local_pts, fill=outer_color, width=outer_width, joint="curve")
    outer_img = outer_img.filter(ImageFilter.GaussianBlur(radius=outer_blur))

    mid_img = Image.new("RGBA", (sub_w, sub_h), (0, 0, 0, 0))
    ImageDraw.Draw(mid_img).line(local_pts, fill=mid_color, width=mid_width, joint="curve")
    mid_img = mid_img.filter(ImageFilter.GaussianBlur(radius=mid_blur))

    core_img = Image.new("RGBA", (sub_w, sub_h), (0, 0, 0, 0))
    ImageDraw.Draw(core_img).line(local_pts, fill=core_color, width=core_width, joint="curve")

    comp = Image.alpha_composite(outer_img, mid_img)
    comp = Image.alpha_composite(comp, core_img)
    canvas.alpha_composite(comp, (min_x, min_y))


def generate_lightning_branch(x1, y1, x2, y2, rng, displace=36.0, min_len=8.0):
    """
    Recursively midpoint-displaces a line segment to create jagged high-voltage lightning bolts.
    """
    dx = x2 - x1
    dy = y2 - y1
    dist = math.hypot(dx, dy)
    if dist < min_len:
        return [(x1, y1), (x2, y2)]

    mx = (x1 + x2) * 0.5
    my = (y1 + dy * 0.5)
    # Normal vector
    nx = -dy / (dist + 1e-6)
    ny = dx / (dist + 1e-6)
    offset = (rng.uniform(-1.0, 1.0)) * displace
    mx += nx * offset
    my += ny * offset

    left_pts = generate_lightning_branch(x1, y1, mx, my, rng, displace * 0.52, min_len)
    right_pts = generate_lightning_branch(mx, my, x2, y2, rng, displace * 0.52, min_len)
    return left_pts[:-1] + right_pts


def draw_lightning_bolt(canvas, x1, y1, x2, y2, rng, main_displace=38.0, branch_prob=0.35):
    """
    Draws a high-voltage electric purple/magenta lightning bolt with offshoot plasma veins.
    """
    main_pts = generate_lightning_branch(x1, y1, x2, y2, rng, displace=main_displace, min_len=9.0)
    draw_glowing_polyline(
        canvas,
        main_pts,
        core_color=(250, 245, 255, 245),
        mid_color=(217, 70, 239, 220),
        outer_color=(147, 51, 234, 190),
        core_width=2,
        mid_width=6,
        outer_width=14,
        mid_blur=3,
        outer_blur=9
    )

    # Secondary sub-branches (plasma veins)
    n_pts = len(main_pts)
    if n_pts > 6:
        for idx in range(2, n_pts - 2, max(2, n_pts // 5)):
            if rng.uniform(0, 1) < branch_prob:
                bx1, by1 = main_pts[idx]
                angle = math.atan2(y2 - y1, x2 - x1) + rng.uniform(-0.85, 0.85)
                blen = rng.uniform(45, 115)
                bx2 = bx1 + math.cos(angle) * blen
                by2 = by1 + math.sin(angle) * blen
                sub_pts = generate_lightning_branch(bx1, by1, bx2, by2, rng, displace=16.0, min_len=8.0)
                draw_glowing_polyline(
                    canvas,
                    sub_pts,
                    core_color=(240, 171, 252, 210),
                    mid_color=(168, 85, 247, 170),
                    outer_color=(126, 34, 206, 130),
                    core_width=1,
                    mid_width=3,
                    outer_width=7,
                    mid_blur=2,
                    outer_blur=5
                )


def draw_card17_spetsnaz_atmosphere(bg, cutouts_dir="cutouts"):
    """
    Card 17 (SPETSNAZ GHOST, Rating 100, Sub 'KAR98K PHANTOM // LEVEL-3 APEX'):
    - Noir volumetric battlefield smoke infused with glowing neon violet/magenta plasma mist
    - Sniper reticle / crosshair HUD rings behind the operative
    - Electric purple lightning arcs
    """
    rng = np.random.RandomState(1701)

    # 1. Volumetric Noir Battlefield Smoke & Neon Violet/Magenta Plasma Mist
    yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
    smoke_layer = np.zeros((HEIGHT, WIDTH, 4), dtype=np.float32)

    # Multi-frequency organic plasma mist puffs in lower and mid battlefield zones
    smoke_puffs = [
        (160, 680, 260, 160, (126, 34, 206), 0.42),
        (560, 640, 280, 180, (168, 85, 247), 0.38),
        (360, 760, 340, 150, (217, 70, 239), 0.35),
        (130, 340, 220, 190, (88, 28, 135), 0.32),
        (590, 310, 230, 180, (147, 51, 234), 0.32),
        (360, 260, 290, 220, (192, 38, 211), 0.28),
    ]
    # Add turbulent wave modulation
    wave = (
        np.sin(xx * 0.018 + yy * 0.012) * 0.5
        + np.cos(xx * 0.031 - yy * 0.024) * 0.35
        + np.sin((xx + yy) * 0.009) * 0.4
    )
    wave_norm = np.clip((wave + 1.25) / 2.5, 0.25, 1.0)

    for cx, cy, rx, ry, col, strength in smoke_puffs:
        dist_sq = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
        falloff = np.exp(-dist_sq * 1.45) * wave_norm * strength
        for c in range(3):
            smoke_layer[:, :, c] += col[c] * falloff
        smoke_layer[:, :, 3] += falloff * 215.0

    smoke_rgba = np.clip(smoke_layer, 0, 255).astype(np.uint8)
    smoke_img = Image.fromarray(smoke_rgba, mode="RGBA").filter(ImageFilter.GaussianBlur(radius=18))
    bg.alpha_composite(smoke_img)

    # 2. Glowing Sniper Reticle / Crosshair HUD Rings behind the operative
    ret_cx, ret_cy = WIDTH // 2, int(HEIGHT * 0.37)
    ret_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    ret_draw = ImageDraw.Draw(ret_layer)

    # Concentric tactical rings
    r_outer = 235
    r_mid = 175
    r_inner = 110

    ret_draw.ellipse(
        [ret_cx - r_outer, ret_cy - r_outer, ret_cx + r_outer, ret_cy + r_outer],
        outline=(168, 85, 247, 155), width=2
    )
    ret_draw.ellipse(
        [ret_cx - r_mid, ret_cy - r_mid, ret_cx + r_mid, ret_cy + r_mid],
        outline=(217, 70, 239, 190), width=3
    )
    ret_draw.ellipse(
        [ret_cx - r_inner, ret_cy - r_inner, ret_cx + r_inner, ret_cy + r_inner],
        outline=(240, 171, 252, 165), width=2
    )

    # Segmented heavy ballistic arc brackets on outer ring
    for start_deg in [20, 110, 200, 290]:
        ret_draw.arc(
            [ret_cx - r_outer - 10, ret_cy - r_outer - 10, ret_cx + r_outer + 10, ret_cy + r_outer + 10],
            start=start_deg, end=start_deg + 50,
            fill=(245, 208, 254, 220), width=4
        )

    # Crosshair axis lines with rangefinder mil-dots
    ret_draw.line([(ret_cx - r_outer - 35, ret_cy), (ret_cx - 45, ret_cy)], fill=(217, 70, 239, 200), width=2)
    ret_draw.line([(ret_cx + 45, ret_cy), (ret_cx + r_outer + 35, ret_cy)], fill=(217, 70, 239, 200), width=2)
    ret_draw.line([(ret_cx, ret_cy - r_outer - 35), (ret_cx, ret_cy - 45)], fill=(217, 70, 239, 200), width=2)
    ret_draw.line([(ret_cx, ret_cy + 45), (ret_cx, ret_cy + r_outer + 35)], fill=(217, 70, 239, 200), width=2)

    # Mil-dot ticks along axes
    for d in range(65, r_outer + 15, 24):
        tick_h = 8 if (d // 24) % 2 == 0 else 4
        for sign in (-1, 1):
            tx = ret_cx + sign * d
            ret_draw.line([(tx, ret_cy - tick_h), (tx, ret_cy + tick_h)], fill=(245, 208, 254, 220), width=2)
            ty = ret_cy + sign * d
            ret_draw.line([(ret_cx - tick_h, ty), (ret_cx + tick_h, ty)], fill=(245, 208, 254, 220), width=2)

    # Add neon bloom to the sniper reticle
    ret_glow = ret_layer.filter(ImageFilter.GaussianBlur(radius=7))
    bg.alpha_composite(ret_glow)
    bg.alpha_composite(ret_layer)

    # 3. High-voltage electric purple lightning arcs surging from top corners & behind sniper
    draw_lightning_bolt(bg, 45, 95, 265, 350, rng, main_displace=34.0, branch_prob=0.45)
    draw_lightning_bolt(bg, WIDTH - 45, 85, WIDTH - 255, 360, rng, main_displace=36.0, branch_prob=0.45)
    draw_lightning_bolt(bg, 85, 620, 260, 440, rng, main_displace=28.0, branch_prob=0.35)
    draw_lightning_bolt(bg, WIDTH - 75, 630, WIDTH - 250, 450, rng, main_displace=28.0, branch_prob=0.35)


def draw_card18_moonlight_ronin_background(bg, cutouts_dir="cutouts"):
    """
    Card 18 (MOONLIGHT RONIN, Rating 100, Sub 'SHADOW SAMURAI // ECLIPSE BLADE'):
    - Starry violet night cosmos
    - Extracted Full Moon (`decor_18_moon.png` if available, or procedural high-res lunar crater sphere)
      tinted with a mystical neon violet-silver halo in the upper-left/mid-left sky
    - Eclipse energy rays & electric purple lightning arcs
    """
    rng = np.random.RandomState(1802)

    # 1. Deep Starry Violet Night Cosmos in Upper Half
    star_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    star_draw = ImageDraw.Draw(star_layer)
    for _ in range(130):
        sx = rng.randint(24, WIDTH - 24)
        sy = rng.randint(24, int(HEIGHT * 0.65))
        sr = rng.uniform(0.7, 2.3)
        sa = rng.randint(90, 245)
        scol = (250, 245, 255, sa) if rng.rand() > 0.35 else (240, 171, 252, sa)
        star_draw.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=scol)
        if sr > 1.7:
            # 4-point star flare
            fl = sr * 3.5
            star_draw.line([(sx - fl, sy), (sx + fl, sy)], fill=(217, 70, 239, int(sa * 0.7)), width=1)
            star_draw.line([(sx, sy - fl), (sx, sy + fl)], fill=(217, 70, 239, int(sa * 0.7)), width=1)
    bg.alpha_composite(star_layer)

    # 2. Mystical Full Moon in Upper-Left / Mid-Left Sky (positioned cleanly below badge so no corner overlaps)
    moon_cx, moon_cy = 185, 340
    moon_r = 98

    # Outer mystical neon violet-magenta lunar corona
    corona_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    corona_draw = ImageDraw.Draw(corona_layer)
    for r in range(int(moon_r * 2.2), moon_r - 12, -4):
        t = 1.0 - (r - moon_r) / float(moon_r * 1.2 + 1e-5)
        t = max(0.0, min(1.0, t))
        alpha = int(155 * (t ** 1.7))
        col = (168, 85, 247, alpha) if r > moon_r * 1.35 else (217, 70, 239, alpha)
        corona_draw.ellipse([moon_cx - r, moon_cy - r, moon_cx + r, moon_cy + r], fill=col)
    bg.alpha_composite(corona_layer.filter(ImageFilter.GaussianBlur(radius=9)))

    # Check if extracted decor_18_moon.png exists
    moon_paths = [
        os.path.join(cutouts_dir, "decor_18_moon.png"),
        os.path.join("cutouts", "decor_18_moon.png")
    ]
    moon_path = next((p for p in moon_paths if os.path.exists(p)), None)

    if moon_path:
        try:
            moon_src = Image.open(moon_path).convert("RGBA")
            mbbox = moon_src.getbbox()
            if mbbox:
                moon_src = moon_src.crop(mbbox)
            target_d = moon_r * 2 + 44  # Account for soft outer corona in cropped asset so solid lunar disc matches moon_r
            moon_resized = moon_src.resize((target_d, target_d), Image.Resampling.LANCZOS)
            # Tint with mystical violet-silver highlight while preserving authentic lunar crater detail
            m_arr = np.array(moon_resized, dtype=np.float32)
            luma = (0.299 * m_arr[:, :, 0] + 0.587 * m_arr[:, :, 1] + 0.114 * m_arr[:, :, 2]) / 255.0
            tinted = np.zeros_like(m_arr)
            # Blend original crisp lunar craters with mystical neon lavender-silver
            tinted[:, :, 0] = np.clip(m_arr[:, :, 0] * 0.45 + (140 + luma * 115) * 0.55, 0, 255)
            tinted[:, :, 1] = np.clip(m_arr[:, :, 1] * 0.45 + (115 + luma * 130) * 0.55, 0, 255)
            tinted[:, :, 2] = np.clip(m_arr[:, :, 2] * 0.45 + (210 + luma * 45) * 0.55, 0, 255)
            tinted[:, :, 3] = np.clip(m_arr[:, :, 3] * 1.12, 0, 255)
            moon_tinted = Image.fromarray(tinted.astype(np.uint8), mode="RGBA")
            moon_tinted = ImageEnhance.Contrast(moon_tinted).enhance(1.20)
            bg.alpha_composite(moon_tinted, (moon_cx - target_d // 2, moon_cy - target_d // 2))
        except Exception as e:
            print(f"Warning: Could not load decor_18_moon.png ({e}), using procedural moon.")
            moon_path = None

    if not moon_path:
        # High-resolution procedural lunar sphere with realistic maria craters & neon violet-silver rim
        d = moon_r * 2
        my, mx = np.mgrid[0:d, 0:d].astype(np.float32)
        dx = (mx - moon_r) / float(moon_r)
        dy = (my - moon_r) / float(moon_r)
        dist2 = dx * dx + dy * dy
        inside = dist2 <= 1.0
        z = np.sqrt(np.clip(1.0 - dist2, 0.0, 1.0))

        # Procedural lunar maria (craters & seas)
        maria = (
            np.sin(dx * 5.2 + dy * 3.1) * 0.18
            + np.cos(dx * 9.5 - dy * 7.4) * 0.10
            + np.sin((dx * dx + dy * dy) * 11.0) * 0.08
        )
        # Spherical limb illumination + inner glow
        luma = np.clip(0.76 * z + 0.28 + maria, 0.25, 1.0)
        rim_factor = np.clip(1.0 - z, 0.0, 1.0) ** 1.6

        moon_arr = np.zeros((d, d, 4), dtype=np.uint8)
        r_ch = np.clip(175 * luma + 75 * rim_factor, 0, 255)
        g_ch = np.clip(155 * luma + 25 * rim_factor, 0, 255)
        b_ch = np.clip(225 * luma + 30 * rim_factor, 0, 255)
        # Anti-aliased edge
        edge_alpha = np.clip((1.0 - np.sqrt(dist2)) * moon_r * 0.8, 0.0, 1.0) * 250.0

        moon_arr[:, :, 0] = r_ch.astype(np.uint8)
        moon_arr[:, :, 1] = g_ch.astype(np.uint8)
        moon_arr[:, :, 2] = b_ch.astype(np.uint8)
        moon_arr[:, :, 3] = np.where(inside, edge_alpha, 0).astype(np.uint8)

        moon_img = Image.fromarray(moon_arr, mode="RGBA")
        bg.alpha_composite(moon_img, (moon_cx - moon_r, moon_cy - moon_r))

    # Crisp glowing ring around moon limb
    limb_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    ImageDraw.Draw(limb_layer).ellipse(
        [moon_cx - moon_r - 2, moon_cy - moon_r - 2, moon_cx + moon_r + 2, moon_cy + moon_r + 2],
        outline=(245, 208, 254, 210), width=3
    )
    bg.alpha_composite(limb_layer.filter(ImageFilter.GaussianBlur(radius=3)))
    bg.alpha_composite(limb_layer)

    # 3. High-voltage eclipse lightning arcs
    draw_lightning_bolt(bg, moon_cx + 60, moon_cy - 55, WIDTH - 90, 150, rng, main_displace=30.0, branch_prob=0.4)
    draw_lightning_bolt(bg, WIDTH - 65, 260, WIDTH - 230, 520, rng, main_displace=32.0, branch_prob=0.4)


def draw_card18_katana_foreground(canvas, cutouts_dir="cutouts"):
    """
    Renders the Planted Katana Sword (`decor_18_katana.png` if available, or procedural glowing Eclipse Katana)
    on the lower-left foreground with a blazing neon purple/magenta edge!
    """
    katana_paths = [
        os.path.join(cutouts_dir, "decor_18_katana.png"),
        os.path.join("cutouts", "decor_18_katana.png")
    ]
    katana_path = next((p for p in katana_paths if os.path.exists(p)), None)

    if katana_path:
        try:
            k_src = Image.open(katana_path).convert("RGBA")
            kbbox = k_src.getbbox()
            if kbbox:
                k_src = k_src.crop(kbbox)
            # Scale cropped katana to stand prominently on lower-left foreground
            target_kh = 415
            k_scale = target_kh / float(k_src.height)
            target_kw = max(1, int(k_src.width * k_scale))
            k_resized = k_src.resize((target_kw, target_kh), Image.Resampling.LANCZOS)
            k_resized = ImageEnhance.Contrast(k_resized).enhance(1.22)
            k_resized = ImageEnhance.Sharpness(k_resized).enhance(1.25)

            # Generate blazing neon purple/magenta rim glow around the katana
            k_outer = apply_neon_rim_glow(k_resized, glow_color=(147, 51, 234), intensity=0.88, blur_radius=13)
            k_glow = apply_neon_rim_glow(k_resized, glow_color=(217, 70, 239), intensity=0.95, blur_radius=5)
            k_hot = apply_neon_rim_glow(k_resized, glow_color=(245, 208, 254), intensity=0.80, blur_radius=2)

            kx = 28
            ky = 472
            canvas.alpha_composite(k_outer, (kx, ky))
            canvas.alpha_composite(k_glow, (kx, ky))
            canvas.alpha_composite(k_hot, (kx, ky))
            canvas.alpha_composite(k_resized, (kx, ky))
            return
        except Exception as e:
            print(f"Warning: Could not load decor_18_katana.png ({e}), using procedural katana.")

    # Procedural planted Eclipse Katana with glowing purple plasma blade edge on lower-left (cleanly beside chevrons)
    kat_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    k_draw = ImageDraw.Draw(kat_layer)

    # Slight tilt planted into the arena floor
    # Hilt top at (180, 475), Tsuba guard at (192, 585), Blade tip planted at (218, 825)
    hilt_pts = [(174, 475), (186, 473), (198, 583), (186, 585)]
    k_draw.polygon(hilt_pts, fill=(24, 10, 40, 255), outline=(217, 70, 239, 240), width=2)
    # Tsuka-ito diamond wrap ticks
    for step in range(8):
        ty = 482 + step * 12
        tx = 176 + step * 1.4
        k_draw.line([(tx, ty), (tx + 10, ty + 6)], fill=(240, 171, 252, 220), width=2)
        k_draw.line([(tx + 10, ty), (tx, ty + 6)], fill=(168, 85, 247, 200), width=1)

    # Tsuba (handguard)
    tsuba_pts = [(166, 584), (218, 580), (220, 590), (168, 594)]
    k_draw.polygon(tsuba_pts, fill=(45, 12, 75, 255), outline=(250, 204, 21, 240), width=2)

    # Blade body + glowing neon plasma edge
    blade_pts = [(187, 592), (199, 590), (220, 820), (211, 825)]
    k_draw.polygon(blade_pts, fill=(35, 14, 62, 245))
    draw_glowing_polyline(
        kat_layer,
        [(199, 590), (220, 820)],
        core_color=(250, 245, 255, 255),
        mid_color=(217, 70, 239, 240),
        outer_color=(147, 51, 234, 200),
        core_width=3,
        mid_width=7,
        outer_width=15,
        mid_blur=3,
        outer_blur=8
    )
    canvas.alpha_composite(kat_layer)


def draw_card19_syndicate_warlord_atmosphere(bg, cutouts_dir="cutouts"):
    """
    Card 19 (SYNDICATE WARLORD, Rating 100, Sub 'THRONE OVERLORD // DUAL BERETTA'):
    - Luxury dark-violet syndicate throne room ambiance (faceted royal diamond lattice & glowing pillars)
    - Neon purple royal crest / sovereign crown geometry behind the armchair/boss
    - Rising violet-gold plasma embers & high-voltage lightning
    """
    rng = np.random.RandomState(1903)

    # 1. Luxury Syndicate Throne Room Architectural Diamond Tufting & Pillars in Upper Background
    arch_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    arch_draw = ImageDraw.Draw(arch_layer)

    # Subtle royal diamond lattice behind throne
    spacing = 64
    for row in range(1, 10):
        cy = row * spacing
        for col in range(1, 11):
            cx = col * spacing
            dist_center = math.hypot(cx - WIDTH * 0.5, cy - HEIGHT * 0.36)
            if dist_center < 310:
                alpha = int(max(0, (1.0 - dist_center / 310.0) * 55))
                d_pts = [(cx, cy - 28), (cx + 28, cy), (cx, cy + 28), (cx - 28, cy)]
                arch_draw.polygon(d_pts, outline=(168, 85, 247, alpha), width=1)
                arch_draw.ellipse([cx - 2, cy - 2, cx + 2, cy + 2], fill=(240, 171, 252, int(alpha * 1.4)))

    bg.alpha_composite(arch_layer)

    # 2. Neon Purple Royal Crest / Sovereign Halo Geometry behind the Boss & Armchair
    crest_cx, crest_cy = WIDTH // 2, int(HEIGHT * 0.34)
    crest_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    c_draw = ImageDraw.Draw(crest_layer)

    # Outer octagonal syndicate sovereign seal
    oct_pts = []
    r_seal = 230
    for i in range(8):
        ang = i * (math.pi / 4.0) + (math.pi / 8.0)
        oct_pts.append((crest_cx + math.cos(ang) * r_seal, crest_cy + math.sin(ang) * r_seal))
    draw_glowing_polyline(
        crest_layer,
        oct_pts,
        core_color=(240, 171, 252, 200),
        mid_color=(217, 70, 239, 170),
        outer_color=(147, 51, 234, 140),
        core_width=2,
        mid_width=6,
        outer_width=14,
        mid_blur=4,
        outer_blur=9,
        closed=True
    )

    # Inner ornate syndicate crown / crest above head level
    crown_y = 148
    crown_pts = [
        (crest_cx - 115, crown_y + 42),
        (crest_cx - 135, crown_y - 12),
        (crest_cx - 68, crown_y + 16),
        (crest_cx, crown_y - 38),
        (crest_cx + 68, crown_y + 16),
        (crest_cx + 135, crown_y - 12),
        (crest_cx + 115, crown_y + 42),
    ]
    draw_glowing_polyline(
        crest_layer,
        crown_pts,
        core_color=(254, 240, 138, 240),
        mid_color=(217, 70, 239, 220),
        outer_color=(168, 85, 247, 190),
        core_width=3,
        mid_width=7,
        outer_width=15,
        mid_blur=4,
        outer_blur=10,
        closed=True
    )

    # Crown peak plasma jewels
    for jx, jy in [(crest_cx - 135, crown_y - 12), (crest_cx, crown_y - 38), (crest_cx + 135, crown_y - 12)]:
        c_draw.polygon([(jx, jy - 9), (jx + 7, jy), (jx, jy + 9), (jx - 7, jy)], fill=(254, 240, 138, 255), outline=(217, 70, 239, 255))

    bg.alpha_composite(crest_layer)

    # 3. High-voltage syndicate plasma arcs & rising violet-gold embers
    draw_lightning_bolt(bg, 60, 140, 245, 340, rng, main_displace=30.0, branch_prob=0.4)
    draw_lightning_bolt(bg, WIDTH - 60, 140, WIDTH - 245, 340, rng, main_displace=30.0, branch_prob=0.4)


def create_mythic_pubg_background(card_idx, cutouts_dir="cutouts"):
    """
    Generates the Blazing Neon Purple ('MIFIK') cyber-arena background:
    - Deep cosmic void-violet base (#080212 to #190630)
    - Intense radial neon violet/magenta plasma core (#7E22CE, #A855F7, #D946EF, #F0ABFC)
    - Perspective laser plasma grid in lower arena
    - Card-specific bespoke atmospheric synthesis (Card 17, 18, 19)
    - Right-side vertical blazing neon typography ('MYTHIC SOVEREIGN' + 'FX TDM APEX ARENA // MIFIK')
    - Fiery neon purple, magenta & gold-core plasma embers and diagonal energy beams
    """
    # 1. Smooth vertical cosmic void-violet gradient base (#080212 -> #190630 -> #0A0216)
    yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
    t_vert = yy / float(HEIGHT)
    base_arr = np.zeros((HEIGHT, WIDTH, 4), dtype=np.uint8)
    # Rich cosmic gradient
    base_arr[:, :, 0] = np.clip(8 + 18 * np.sin(t_vert * math.pi), 0, 255).astype(np.uint8)
    base_arr[:, :, 1] = np.clip(2 + 6 * np.sin(t_vert * math.pi), 0, 255).astype(np.uint8)
    base_arr[:, :, 2] = np.clip(18 + 34 * np.sin(t_vert * math.pi), 0, 255).astype(np.uint8)
    base_arr[:, :, 3] = 255
    bg = Image.fromarray(base_arr, mode="RGBA")

    # 2. Intense Radial Neon Violet/Magenta Plasma Core behind character torso/head
    center_x, center_y = WIDTH // 2, int(HEIGHT * 0.40)
    radius_max = int(WIDTH * 0.84)

    dist = np.hypot(xx - center_x, (yy - center_y) * 0.88)
    t_rad = np.clip(1.0 - dist / float(radius_max), 0.0, 1.0)

    # Multi-stop plasma color ramp: #7E22CE -> #A855F7 -> #D946EF -> #F0ABFC
    rad_arr = np.zeros((HEIGHT, WIDTH, 4), dtype=np.uint8)
    r_p = np.clip(126 * (t_rad ** 0.9) + 114 * (t_rad ** 2.4), 0, 255)
    g_p = np.clip(34 * (t_rad ** 0.9) + 137 * (t_rad ** 2.8), 0, 255)
    b_p = np.clip(206 * (t_rad ** 0.8) + 46 * (t_rad ** 2.2), 0, 255)
    a_p = np.clip(195 * (t_rad ** 1.45), 0, 255)

    rad_arr[:, :, 0] = r_p.astype(np.uint8)
    rad_arr[:, :, 1] = g_p.astype(np.uint8)
    rad_arr[:, :, 2] = b_p.astype(np.uint8)
    rad_arr[:, :, 3] = a_p.astype(np.uint8)
    bg = Image.alpha_composite(bg, Image.fromarray(rad_arr, mode="RGBA"))

    # 3. Tactical Perspective Neon Violet-Magenta Laser Grid in bottom half
    grid_img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    grid_draw = ImageDraw.Draw(grid_img)
    horizon_y = int(HEIGHT * 0.44)

    # Glowing horizon plasma seam
    draw_glowing_polyline(
        grid_img,
        [(20, horizon_y), (WIDTH - 20, horizon_y)],
        core_color=(245, 208, 254, 150),
        mid_color=(217, 70, 239, 120),
        outer_color=(147, 51, 234, 90),
        core_width=2,
        mid_width=6,
        outer_width=14,
        mid_blur=4,
        outer_blur=10
    )

    vp_x, vp_y = WIDTH // 2, horizon_y
    for angle_deg in range(-76, 77, 10):
        rad = math.radians(angle_deg)
        x2 = vp_x + math.sin(rad) * 960
        y2 = vp_y + math.cos(rad) * 960
        grid_draw.line([(vp_x, vp_y), (x2, y2)], fill=(217, 70, 239, 62), width=1)

    for i in range(1, 16):
        y_pos = horizon_y + int((i / 15.0) ** 1.75 * (HEIGHT - horizon_y))
        alpha = int(28 + 70 * (i / 15.0))
        col = (217, 70, 239, alpha) if i % 2 == 0 else (168, 85, 247, alpha)
        grid_draw.line([(0, y_pos), (WIDTH, y_pos)], fill=col, width=1)

    # Subtle bloom on the perspective grid
    grid_bloom = grid_img.filter(ImageFilter.GaussianBlur(radius=3))
    bg = Image.alpha_composite(bg, grid_bloom)
    bg = Image.alpha_composite(bg, grid_img)

    # 4. Card-Specific Atmospheric Background Elements
    if card_idx == 17:
        draw_card17_spetsnaz_atmosphere(bg, cutouts_dir)
    elif card_idx == 18:
        draw_card18_moonlight_ronin_background(bg, cutouts_dir)
    elif card_idx == 19:
        draw_card19_syndicate_warlord_atmosphere(bg, cutouts_dir)
    else:
        rng_def = np.random.RandomState(card_idx * 31)
        draw_lightning_bolt(bg, 50, 100, 250, 350, rng_def)
        draw_lightning_bolt(bg, WIDTH - 50, 100, WIDTH - 250, 350, rng_def)

    # 5. Right-Side Vertical Blazing Neon Typography (drawn in HUD layer for Card 19 so it stays on top of throne/elbows)
    if card_idx != 19:
        vert_w, vert_h = HEIGHT, 240
        vert_text_img = Image.new("RGBA", (vert_w, vert_h), (0, 0, 0, 0))

        font_vert_large = get_font(FONT_AGENCY_BOLD, 66, FONT_IMPACT)
        font_vert_small = get_font(FONT_AGENCY_BOLD, 29, FONT_IMPACT)

        draw_glowing_neon_text(
            vert_text_img,
            (240, 24),
            "MYTHIC SOVEREIGN",
            font_vert_large,
            core_color=(250, 245, 255, 245),
            rim_color=(240, 171, 252, 255),
            mid_glow_color=(217, 70, 239, 230),
            outer_bloom_color=(147, 51, 234, 200),
            shadow_offset=(2, 2),
            outer_radius=13,
            mid_radius=5,
            rim_radius=2
        )

        draw_glowing_neon_text(
            vert_text_img,
            (243, 104),
            "FX TDM APEX ARENA // MIFIK",
            font_vert_small,
            core_color=(245, 208, 254, 240),
            rim_color=(217, 70, 239, 240),
            mid_glow_color=(168, 85, 247, 210),
            outer_bloom_color=(126, 34, 206, 180),
            shadow_offset=(1, 2),
            outer_radius=9,
            mid_radius=4,
            rim_radius=1
        )

        vert_rotated = vert_text_img.rotate(90, expand=True)
        bg.alpha_composite(vert_rotated, (WIDTH - 170, 0))

    # 6. Diagonal Neon Laser Speed Beams & Plasma Embers
    beam_img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    beam_draw = ImageDraw.Draw(beam_img)
    for offset in range(-200, WIDTH + 400, 145):
        beam_draw.line([(offset, 0), (offset - 280, HEIGHT)], fill=(217, 70, 239, 26), width=2)
        beam_draw.line([(offset + 4, 0), (offset - 276, HEIGHT)], fill=(168, 85, 247, 16), width=5)
    bg = Image.alpha_composite(bg, beam_img)

    # Glowing plasma embers & sparks
    rng_part = np.random.RandomState(99 + card_idx * 23)
    part_img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    part_draw = ImageDraw.Draw(part_img)
    for _ in range(95):
        px = rng_part.randint(22, WIDTH - 22)
        py = rng_part.randint(45, HEIGHT - 95)
        pr = rng_part.uniform(1.3, 4.2)
        pa = rng_part.randint(95, 245)
        roll = rng_part.rand()
        if roll < 0.50:
            col = (217, 70, 239, pa)   # Neon Magenta
        elif roll < 0.80:
            col = (168, 85, 247, pa)   # Electric Violet
        else:
            col = (254, 240, 138, pa)  # Mythic Gold-Core Spark
        # Outer spark bloom
        part_draw.ellipse(
            [px - pr * 2.8, py - pr * 2.8, px + pr * 2.8, py + pr * 2.8],
            fill=(col[0], col[1], col[2], int(pa * 0.32))
        )
        # Mid spark
        part_draw.ellipse(
            [px - pr, py - pr, px + pr, py + pr],
            fill=col
        )
        # White-hot center on larger embers
        if pr > 2.4:
            part_draw.ellipse(
                [px - pr * 0.45, py - pr * 0.45, px + pr * 0.45, py + pr * 0.45],
                fill=(255, 255, 255, min(255, int(pa * 1.1)))
            )

    bg = Image.alpha_composite(bg, part_img)
    return bg


def apply_neon_rim_glow(character_cutout, glow_color=(217, 70, 239), intensity=0.72, blur_radius=6, suppress_crop_borders=True):
    """
    Creates an outer neon rim light behind the character silhouette.
    Uses smart outer-only subtraction so the glow never muddies anti-aliased edges.
    When `suppress_crop_borders=True`, suppresses artificial rim glow along left/right/bottom
    image crop boundaries where a weapon, elbow, or smoke touches the edge of the source photo.
    """
    alpha = character_cutout.split()[3]
    filter_size = max(3, int(blur_radius) | 1)
    dilated = alpha.filter(ImageFilter.MaxFilter(filter_size)).filter(ImageFilter.GaussianBlur(radius=blur_radius))
    outer_glow = ImageChops.subtract(dilated, alpha)

    arr = np.array(outer_glow, dtype=np.float32) * float(intensity)
    if suppress_crop_borders:
        h, w = arr.shape
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        margin_x = max(24.0, blur_radius * 2.5 + 10.0)
        margin_bot = max(32.0, blur_radius * 2.5 + 16.0)
        left_mask = np.clip(xx / margin_x, 0.0, 1.0) ** 1.5
        right_mask = np.clip((w - 1 - xx) / margin_x, 0.0, 1.0) ** 1.5
        bot_mask = np.clip((h - 1 - yy) / margin_bot, 0.0, 1.0) ** 1.5
        arr *= (left_mask * right_mask * bot_mask)

    outer_glow = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

    glow_layer = Image.new("RGBA", character_cutout.size, (glow_color[0], glow_color[1], glow_color[2], 0))
    glow_layer.putalpha(outer_glow)
    return glow_layer


def apply_mythic_dual_rim_glow(character_cutout, intensity=0.82, suppress_crop_borders=True):
    """
    Applies a multi-pass Blazing Neon Purple (#9333EA wide aura) + Electric Magenta-Pink (#D946EF / #F0ABFC tight rim)
    around the Mythic character cutout so the operative radiates fiery violet plasma.
    """
    wide_aura = apply_neon_rim_glow(character_cutout, glow_color=(147, 51, 234), intensity=intensity * 0.85, blur_radius=13, suppress_crop_borders=suppress_crop_borders)
    tight_rim = apply_neon_rim_glow(character_cutout, glow_color=(217, 70, 239), intensity=intensity, blur_radius=5, suppress_crop_borders=suppress_crop_borders)
    hot_edge = apply_neon_rim_glow(character_cutout, glow_color=(245, 208, 254), intensity=intensity * 0.65, blur_radius=2, suppress_crop_borders=suppress_crop_borders)

    combined = Image.alpha_composite(wide_aura, tight_rim)
    combined = Image.alpha_composite(combined, hot_edge)
    return combined


def draw_mythic_chevrons(hud_img):
    """
    Upgraded Left-Side Stacked Neon Chevrons:
    9 stacked chevrons on the left, rendered with real Gaussian neon purple/magenta bloom
    + bright #F5D0FE laser edges.
    """
    chevron_start_y = int(HEIGHT * 0.76)
    chevron_spacing = 38

    bloom_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    bloom_draw = ImageDraw.Draw(bloom_layer)

    crisp_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    crisp_draw = ImageDraw.Draw(crisp_layer)

    for i in range(9):
        cy = chevron_start_y - i * chevron_spacing
        alpha = int(115 + i * 16)
        pts = [
            (28, cy + 18),
            (96, cy),
            (164, cy + 18),
            (164, cy + 28),
            (96, cy + 10),
            (28, cy + 28)
        ]
        # Bloom fill & thick neon stroke for Gaussian blur
        bloom_draw.polygon(pts, fill=(168, 85, 247, int(alpha * 0.75)))
        bloom_draw.line([(28, cy + 18), (96, cy), (164, cy + 18)], fill=(217, 70, 239, alpha), width=7)

        # Crisp translucent plasma fill
        crisp_draw.polygon(pts, fill=(147, 51, 234, int(alpha * 0.50)))
        # Bright #F5D0FE laser top edge
        crisp_draw.line([(28, cy + 18), (96, cy), (164, cy + 18)], fill=(245, 208, 254, min(255, alpha + 25)), width=3)
        # Secondary #D946EF lower edge
        crisp_draw.line([(28, cy + 28), (96, cy + 10), (164, cy + 28)], fill=(217, 70, 239, int(alpha * 0.85)), width=2)

    bloom_blurred = bloom_layer.filter(ImageFilter.GaussianBlur(radius=8))
    mid_blurred = bloom_layer.filter(ImageFilter.GaussianBlur(radius=3))

    hud_img.alpha_composite(bloom_blurred)
    hud_img.alpha_composite(mid_blurred)
    hud_img.alpha_composite(crisp_layer)


def draw_mythic_stars(hud_img, stars_x, stars_y, num_stars=6, star_spacing=31):
    """
    Upgraded 6-Star Mythic Rating Bar (★★★★★★):
    Renders 6 blazing neon magenta-violet stars with intense outer bloom and bright white-gold hot centers
    so Mythic cards immediately look a tier above Standard 5-star cards.
    """
    bloom_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    b_draw = ImageDraw.Draw(bloom_layer)

    core_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    c_draw = ImageDraw.Draw(core_layer)

    for s in range(num_stars):
        sx = stars_x + s * star_spacing
        sy = stars_y
        r_outer = 13.0
        r_inner = 5.8
        star_pts = []
        inner_core_pts = []
        for i in range(10):
            angle = i * math.pi / 5.0 - math.pi / 2.0
            r = r_outer if i % 2 == 0 else r_inner
            star_pts.append((sx + r * math.cos(angle), sy + r * math.sin(angle)))
            rc = r * 0.58
            inner_core_pts.append((sx + rc * math.cos(angle), sy + rc * math.sin(angle)))

        # Outer neon purple/magenta aura star
        b_draw.polygon(star_pts, fill=(217, 70, 239, 255), outline=(147, 51, 234, 255), width=4)

        # Crisp neon magenta-violet crystal body
        c_draw.polygon(star_pts, fill=(217, 70, 239, 255), outline=(245, 208, 254, 255), width=2)
        # Bright white-gold hot center
        c_draw.polygon(inner_core_pts, fill=(254, 240, 138, 255))
        c_draw.ellipse([sx - 2.2, sy - 2.2, sx + 2.2, sy + 2.2], fill=(255, 255, 255, 255))

    hud_img.alpha_composite(bloom_layer.filter(ImageFilter.GaussianBlur(radius=9)))
    hud_img.alpha_composite(bloom_layer.filter(ImageFilter.GaussianBlur(radius=3)))
    hud_img.alpha_composite(core_layer)


def draw_mythic_plasma_frame(hud_img):
    """
    Upgraded Double/Triple Blazing Neon Plasma Frame:
    - Outer chamfered frame with multi-pass Gaussian neon bloom (#A855F7 + #D946EF outer halo + #F5D0FE hot inner core line)
    - Secondary inner neon laser border with chamfered corner energy brackets
    - Corner plasma energy nodes & hexagonal/circuit energy traces in the corners
    """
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

    third_pts = [
        (34, 24),
        (WIDTH - 34, 24),
        (WIDTH - 24, 34),
        (WIDTH - 24, HEIGHT - 34),
        (WIDTH - 34, HEIGHT - 24),
        (34, HEIGHT - 24),
        (24, HEIGHT - 34),
        (24, 34)
    ]

    # 1. Multi-pass Gaussian neon bloom on outer frame
    draw_glowing_polyline(
        hud_img,
        outer_pts,
        core_color=(245, 208, 254, 255),
        mid_color=(217, 70, 239, 245),
        outer_color=(168, 85, 247, 220),
        core_width=4,
        mid_width=10,
        outer_width=20,
        mid_blur=5,
        outer_blur=13,
        closed=True
    )

    # 2. Inner laser frame line with glow
    draw_glowing_polyline(
        hud_img,
        inner_pts,
        core_color=(240, 171, 252, 235),
        mid_color=(168, 85, 247, 190),
        outer_color=(126, 34, 206, 150),
        core_width=2,
        mid_width=5,
        outer_width=10,
        mid_blur=3,
        outer_blur=7,
        closed=True
    )

    frame_draw = ImageDraw.Draw(hud_img)
    # 3. Third ultra-fine circuit trace line
    frame_draw.polygon(third_pts, outline=(217, 70, 239, 115), width=1)

    # 4. Corner Plasma Energy Nodes / Lightning Brackets + Circuit Traces
    corners = [
        # (corner_tri, bracket_lines, node_center)
        (
            [(10, 10), (36, 10), (10, 36)],
            [(14, 52), (14, 26), (26, 14), (58, 14)],
            (24, 24)
        ),
        (
            [(WIDTH - 10, 10), (WIDTH - 36, 10), (WIDTH - 10, 36)],
            [(WIDTH - 14, 52), (WIDTH - 14, 26), (WIDTH - 26, 14), (WIDTH - 58, 14)],
            (WIDTH - 24, 24)
        ),
        (
            [(10, HEIGHT - 10), (36, HEIGHT - 10), (10, HEIGHT - 36)],
            [(14, HEIGHT - 52), (14, HEIGHT - 26), (26, HEIGHT - 14), (58, HEIGHT - 14)],
            (24, HEIGHT - 24)
        ),
        (
            [(WIDTH - 10, HEIGHT - 10), (WIDTH - 36, HEIGHT - 10), (WIDTH - 10, HEIGHT - 36)],
            [(WIDTH - 14, HEIGHT - 52), (WIDTH - 14, HEIGHT - 26), (WIDTH - 26, HEIGHT - 14), (WIDTH - 58, HEIGHT - 14)],
            (WIDTH - 24, HEIGHT - 24)
        ),
    ]

    for tri_pts, b_pts, (nx, ny) in corners:
        frame_draw.polygon(tri_pts, fill=(217, 70, 239, 255), outline=(250, 245, 255, 255), width=1)
        draw_glowing_polyline(
            hud_img,
            b_pts,
            core_color=(250, 245, 255, 255),
            mid_color=(240, 171, 252, 230),
            outer_color=(168, 85, 247, 190),
            core_width=2,
            mid_width=5,
            outer_width=10,
            mid_blur=2,
            outer_blur=6
        )
        # Glowing diamond energy node in corner
        frame_draw.polygon(
            [(nx, ny - 5), (nx + 5, ny), (nx, ny + 5), (nx - 5, ny)],
            fill=(254, 240, 138, 255),
            outline=(217, 70, 239, 255)
        )

    # Subtle hexagonal/circuit energy traces near top-right and mid-frame edges
    circuit_traces = [
        [(WIDTH - 24, 95), (WIDTH - 38, 109), (WIDTH - 38, 155), (WIDTH - 24, 169)],
        [(24, 240), (36, 252), (36, 295), (24, 307)],
        [(WIDTH - 24, 540), (WIDTH - 36, 552), (WIDTH - 36, 595), (WIDTH - 24, 607)],
    ]
    for trace in circuit_traces:
        frame_draw.line(trace, fill=(240, 171, 252, 165), width=2)
        for tx, ty in [trace[1], trace[2]]:
            frame_draw.ellipse([tx - 3, ty - 3, tx + 3, ty + 3], fill=(245, 208, 254, 230))


def composite_mythic_card(card_data, cutout_path=None, output_png_path=None):
    """
    Composites a complete 720x1020 Mythic ('MIFIK') Blazing Neon Purple PUBG Card.
    Can also render a complete background+HUD preview if `cutout_path` is None or does not exist yet.
    """
    card_idx = card_data.get('id', 17)
    name = card_data.get('name', 'SPETSNAZ GHOST')
    rating = card_data.get('rating', 100)
    sub = card_data.get('sub', 'KAR98K PHANTOM // LEVEL-3 APEX')
    code = card_data.get('code', f"FX-{str(card_idx).zfill(2)}")

    cutouts_dir = os.path.dirname(cutout_path) if cutout_path else "cutouts"
    print(f"=== Compositing MYTHIC ('MIFIK') PUBG Card #{card_idx}: {name} (Rating {rating}) ===")

    # 1. Base Blazing Neon Purple Mythic Background
    card_bg = create_mythic_pubg_background(card_idx, cutouts_dir)

    # 2. Load & Composite Pre-Cutout Character Image (if available)
    if cutout_path and os.path.exists(cutout_path):
        char_cutout = Image.open(cutout_path).convert("RGBA")
        # Crop to active non-transparent bounding box so top sky padding doesn't shrink the character
        cbbox = char_cutout.getbbox()
        if cbbox:
            char_cutout = char_cutout.crop(cbbox)
        cw, ch = char_cutout.size

        # Target character display height per Mythic card (on cropped active subject)
        if card_idx == 17:
            target_h = 840  # Spetsnaz Ghost: rifle barrel at y~55, helmet at y~75, smoky torso anchoring at y~895
            scale = target_h / float(ch)
            new_w = int(cw * scale)
            new_h = int(ch * scale)
        elif card_idx == 18:
            target_h = 825  # Moonlight Ronin: conical kasa hat at y~82, armored legs anchoring at y~907
            scale = target_h / float(ch)
            new_w = int(cw * scale)
            new_h = int(ch * scale)
        elif card_idx == 19:
            # Scale Syndicate Warlord + Royal Tufted Throne so it spans the inner card width (668px, x=26..694)
            # right up to the neon plasma frame and behind the left chevrons & right vertical text — zero mid-card vertical cut!
            new_w = 668
            new_h = 845
        else:
            target_h = int(HEIGHT * 0.82)
            scale = target_h / float(ch)
            new_w = int(cw * scale)
            new_h = int(ch * scale)

        char_resized = char_cutout.resize((new_w, new_h), Image.Resampling.LANCZOS)

        # Esports contrast & sharpness enhancement
        char_resized = ImageEnhance.Contrast(char_resized).enhance(1.16)
        char_resized = ImageEnhance.Sharpness(char_resized).enhance(1.24)

        char_x = (WIDTH - new_w) // 2
        char_y = 65

        if card_idx == 17:
            char_y = 55
            char_x = (WIDTH - new_w) // 2 + 8
            # Feather bottom-left / bottom-right smoky torso & left/right rifle crop edges so smoke blends seamlessly
            c_arr = np.array(char_resized, dtype=np.float32)
            cy_grid, cx_grid = np.mgrid[0:new_h, 0:new_w].astype(np.float32)
            nx = cx_grid / float(max(1, new_w - 1))
            ny = cy_grid / float(max(1, new_h - 1))
            # Feather left/right outermost 4% where rifle touches image border + wider smoke feather in lower 35%
            side_margin = np.where(ny > 0.65, 0.14, 0.035)
            left_fade = np.clip(nx / side_margin, 0.0, 1.0) ** 1.2
            right_fade = np.clip((1.0 - nx) / side_margin, 0.0, 1.0) ** 1.2
            bot_fade = np.clip((1.0 - ny) / 0.08, 0.0, 1.0) ** 1.2
            c_arr[:, :, 3] = np.clip(c_arr[:, :, 3] * left_fade * right_fade * bot_fade, 0, 255)
            char_resized = Image.fromarray(c_arr.astype(np.uint8), mode="RGBA")
        elif card_idx == 18:
            char_y = 82
            char_x = (WIDTH - new_w) // 2 + 48  # Framed by upper-left Full Moon & lower-left Planted Katana
        elif card_idx == 19:
            char_y = 68
            char_x = (WIDTH - new_w) // 2  # x = 26..694 (spans full inner card width behind chevrons & vertical text)
            # Unified Boss + Royal Tufted Leather Throne (`cutout_19.png`):
            # Feather only the outermost 26px near the left/right neon frame borders and bottom behind the banner
            c_arr = np.array(char_resized, dtype=np.float32)
            cy_grid, cx_grid = np.mgrid[0:new_h, 0:new_w].astype(np.float32)
            nx = cx_grid / float(max(1, new_w - 1))
            ny = cy_grid / float(max(1, new_h - 1))
            # Slightly wider fade on the upper throne backrest sides (10%), tight 4% fade at elbow/jeans level near card border
            side_w = np.where(ny < 0.36, 0.10, 0.042)
            left_fade = np.clip(nx / side_w, 0.0, 1.0) ** 1.25
            right_fade = np.clip((1.0 - nx) / side_w, 0.0, 1.0) ** 1.25
            bottom_fade = np.clip((1.0 - ny) / 0.07, 0.0, 1.0) ** 1.2
            c_arr[:, :, 3] = np.clip(c_arr[:, :, 3] * left_fade * right_fade * bottom_fade, 0, 255)
            char_resized = Image.fromarray(c_arr.astype(np.uint8), mode="RGBA")

            # Generate rim glow ONLY around the top contour (Level-3 helmet + top of tufted leather throne backrest + top of shoulders)
            # with zero artificial purple outlines inside under-arm spaces or along left/right borders
            rim_glow = apply_mythic_dual_rim_glow(char_resized, intensity=0.92, suppress_crop_borders=True)
            rg_arr = np.array(rim_glow, dtype=np.float32)
            # Keep full rim glow on helmet & upper throne (ny < 0.32), tapering smoothly to 0 by ny = 0.44
            top_only_mask = np.clip((0.44 - ny) / 0.12, 0.0, 1.0) * np.clip(nx / 0.08, 0.0, 1.0) * np.clip((1.0 - nx) / 0.08, 0.0, 1.0)
            rg_arr[:, :, 3] = np.clip(rg_arr[:, :, 3] * top_only_mask, 0, 255)
            rim_glow = Image.fromarray(rg_arr.astype(np.uint8), mode="RGBA")

            card_bg.alpha_composite(rim_glow, (char_x, char_y))
            card_bg.alpha_composite(char_resized, (char_x, char_y))
            char_resized = None

        # Blazing dual neon purple/magenta rim glow behind character
        if char_resized is not None:
            rim_glow = apply_mythic_dual_rim_glow(char_resized, intensity=0.90, suppress_crop_borders=True)
            card_bg.alpha_composite(rim_glow, (char_x, char_y))
            card_bg.alpha_composite(char_resized, (char_x, char_y))
    else:
        print(f"  [Info] Cutout not provided or not found ({cutout_path}); rendering Background + HUD preview.")

    # For Card 18: Composite the foreground Planted Katana with glowing purple edge on lower-left
    if card_idx == 18:
        draw_card18_katana_foreground(card_bg, cutouts_dir)

    # 3. Foreground HUD Overlay Layer
    hud_img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))

    # 3a. Left-Side Stacked Blazing Neon Chevrons (9 chevrons)
    draw_mythic_chevrons(hud_img)

    # For Card 19: Draw Right-Side Vertical Blazing Neon Typography on hud_img so it overlays cleanly on top of the wide throne/sleeve
    if card_idx == 19:
        vert_w, vert_h = HEIGHT, 240
        vert_text_img = Image.new("RGBA", (vert_w, vert_h), (0, 0, 0, 0))
        font_vert_large = get_font(FONT_AGENCY_BOLD, 66, FONT_IMPACT)
        font_vert_small = get_font(FONT_AGENCY_BOLD, 29, FONT_IMPACT)
        draw_glowing_neon_text(
            vert_text_img,
            (240, 24),
            "MYTHIC SOVEREIGN",
            font_vert_large,
            core_color=(250, 245, 255, 245),
            rim_color=(240, 171, 252, 255),
            mid_glow_color=(217, 70, 239, 230),
            outer_bloom_color=(147, 51, 234, 200),
            shadow_offset=(2, 2),
            outer_radius=13,
            mid_radius=5,
            rim_radius=2
        )
        draw_glowing_neon_text(
            vert_text_img,
            (243, 104),
            "FX TDM APEX ARENA // MIFIK",
            font_vert_small,
            core_color=(245, 208, 254, 240),
            rim_color=(217, 70, 239, 240),
            mid_glow_color=(168, 85, 247, 210),
            outer_bloom_color=(126, 34, 206, 180),
            shadow_offset=(1, 2),
            outer_radius=9,
            mid_radius=4,
            rim_radius=1
        )
        vert_rotated = vert_text_img.rotate(90, expand=True)
        hud_img.alpha_composite(vert_rotated, (WIDTH - 170, 0))

    # Fonts
    font_rating = get_font(FONT_IMPACT, 82, FONT_AGENCY_BOLD)
    font_stage_lbl = get_font(FONT_AGENCY_BOLD, 23, FONT_IMPACT)
    font_stage_num = get_font(FONT_AGENCY_BOLD, 36, FONT_IMPACT)
    font_name = get_font(FONT_AGENCY_BOLD, 52, FONT_IMPACT)
    font_name_sub = get_font(FONT_AGENCY_BOLD, 22, FONT_IMPACT)
    font_badge = get_font(FONT_AGENCY_BOLD, 22, FONT_IMPACT)
    font_fx_logo = get_font(FONT_AGENCY_BOLD, 38, FONT_IMPACT)

    # -------------------------------------------------------------
    # TOP-LEFT TELEMETRY: Blazing Rating ("100"), "MYTHIC // II", & Crest Badge
    # -------------------------------------------------------------
    draw_glowing_neon_text(
        hud_img,
        (38, 32),
        str(rating),
        font_rating,
        core_color=(255, 255, 255, 255),
        rim_color=(245, 208, 254, 255),
        mid_glow_color=(217, 70, 239, 245),
        outer_bloom_color=(147, 51, 234, 230),
        shadow_offset=(3, 4),
        outer_radius=15,
        mid_radius=6,
        rim_radius=2,
        stroke_width=1
    )

    # Stage & Level: "MYTHIC" + Roman numeral "II"
    draw_glowing_neon_text(
        hud_img,
        (42, 128),
        "MYTHIC",
        font_stage_lbl,
        core_color=(245, 208, 254, 255),
        rim_color=(217, 70, 239, 245),
        mid_glow_color=(168, 85, 247, 220),
        outer_bloom_color=(126, 34, 206, 190),
        shadow_offset=(2, 2),
        outer_radius=10,
        mid_radius=4,
        rim_radius=1
    )
    draw_glowing_neon_text(
        hud_img,
        (114, 120),
        "II",
        font_stage_num,
        core_color=(254, 240, 138, 255),
        rim_color=(240, 171, 252, 255),
        mid_glow_color=(217, 70, 239, 235),
        outer_bloom_color=(147, 51, 234, 200),
        shadow_offset=(2, 2),
        outer_radius=11,
        mid_radius=5,
        rim_radius=2
    )

    # Tactical PUBG // MYTHIC OP Crest Badge (with glowing neon border & glowing text)
    badge_x, badge_y = 42, 168
    badge_w, badge_h = 114, 54
    badge_pts = [
        (badge_x, badge_y + 8),
        (badge_x + 8, badge_y),
        (badge_x + badge_w - 8, badge_y),
        (badge_x + badge_w, badge_y + 8),
        (badge_x + badge_w, badge_y + badge_h - 8),
        (badge_x + badge_w - 8, badge_y + badge_h),
        (badge_x + 8, badge_y + badge_h),
        (badge_x, badge_y + badge_h - 8)
    ]
    hud_draw = ImageDraw.Draw(hud_img)
    hud_draw.polygon(badge_pts, fill=(14, 4, 28, 238))
    draw_glowing_polyline(
        hud_img,
        badge_pts,
        core_color=(245, 208, 254, 255),
        mid_color=(217, 70, 239, 230),
        outer_color=(147, 51, 234, 185),
        core_width=2,
        mid_width=5,
        outer_width=10,
        mid_blur=3,
        outer_blur=7,
        closed=True
    )

    draw_glowing_neon_text(
        hud_img,
        (badge_x + 14, badge_y + 5),
        "PUBG",
        get_font(FONT_AGENCY_BOLD, 20),
        core_color=(255, 255, 255, 255),
        rim_color=(240, 171, 252, 240),
        mid_glow_color=(217, 70, 239, 210),
        outer_bloom_color=(147, 51, 234, 170),
        shadow_offset=(1, 2),
        outer_radius=7,
        mid_radius=3,
        rim_radius=1
    )
    draw_glowing_neon_text(
        hud_img,
        (badge_x + 14, badge_y + 27),
        "MYTHIC OP",
        get_font(FONT_AGENCY_BOLD, 17),
        core_color=(245, 208, 254, 255),
        rim_color=(217, 70, 239, 250),
        mid_glow_color=(168, 85, 247, 220),
        outer_bloom_color=(126, 34, 206, 180),
        shadow_offset=(1, 2),
        outer_radius=8,
        mid_radius=3,
        rim_radius=1
    )

    # -------------------------------------------------------------
    # BOTTOM ANGLED MYTHIC NAMEPLATE
    # -------------------------------------------------------------
    banner_y1 = int(HEIGHT * 0.815)
    banner_y2 = int(HEIGHT * 0.895)

    banner_pts = [
        (32, banner_y1 + 18),
        (WIDTH - 32, banner_y1),
        (WIDTH - 32, banner_y2),
        (32, banner_y2 + 18)
    ]
    hud_draw = ImageDraw.Draw(hud_img)
    # Dark obsidian-violet glass plate (rgba(12, 4, 24, 240))
    hud_draw.polygon(banner_pts, fill=(12, 4, 24, 242))

    # Subtle internal diagonal plasma sheen across the nameplate glass
    sheen_pts = [
        (180, banner_y1 + 14),
        (260, banner_y1 + 12),
        (220, banner_y2 + 13),
        (140, banner_y2 + 15)
    ]
    hud_draw.polygon(sheen_pts, fill=(168, 85, 247, 28))

    # Double glowing neon purple/magenta top & bottom laser borders
    draw_glowing_polyline(
        hud_img,
        [(32, banner_y1 + 18), (WIDTH - 32, banner_y1)],
        core_color=(250, 245, 255, 255),
        mid_color=(217, 70, 239, 245),
        outer_color=(147, 51, 234, 215),
        core_width=3,
        mid_width=8,
        outer_width=16,
        mid_blur=4,
        outer_blur=10
    )
    draw_glowing_polyline(
        hud_img,
        [(32, banner_y1 + 23), (WIDTH - 32, banner_y1 + 5)],
        core_color=(240, 171, 252, 190),
        mid_color=(168, 85, 247, 140),
        outer_color=(126, 34, 206, 100),
        core_width=1,
        mid_width=3,
        outer_width=6,
        mid_blur=2,
        outer_blur=5
    )

    draw_glowing_polyline(
        hud_img,
        [(32, banner_y2 + 18), (WIDTH - 32, banner_y2)],
        core_color=(245, 208, 254, 245),
        mid_color=(217, 70, 239, 225),
        outer_color=(147, 51, 234, 190),
        core_width=2,
        mid_width=6,
        outer_width=14,
        mid_blur=3,
        outer_blur=8
    )

    # Character Name with blazing neon purple/magenta outer glow and bright hot core
    name_x = 52
    name_y = banner_y1 + 13
    draw_glowing_neon_text(
        hud_img,
        (name_x, name_y),
        name.upper(),
        font_name,
        core_color=(255, 255, 255, 255),
        rim_color=(245, 208, 254, 255),
        mid_glow_color=(217, 70, 239, 245),
        outer_bloom_color=(147, 51, 234, 225),
        shadow_offset=(2, 3),
        outer_radius=14,
        mid_radius=6,
        rim_radius=2
    )

    # Subtitle rendered in glowing electric lavender/magenta (#F0ABFC with #A855F7 glow)
    sub_y = name_y + 55
    draw_glowing_neon_text(
        hud_img,
        (name_x, sub_y),
        sub.upper(),
        font_name_sub,
        core_color=(245, 208, 254, 255),
        rim_color=(240, 171, 252, 245),
        mid_glow_color=(168, 85, 247, 230),
        outer_bloom_color=(126, 34, 206, 195),
        shadow_offset=(2, 2),
        outer_radius=10,
        mid_radius=4,
        rim_radius=1
    )

    # -------------------------------------------------------------
    # 'MIFIK' RARITY PILL BADGE
    # Blazing neon purple-magenta pill with glowing border, inner plasma gradient & glowing 'MIFIK' text
    # -------------------------------------------------------------
    pill_w, pill_h = 132, 34
    pill_x = WIDTH - 32 - pill_w - 20
    pill_y = banner_y1 + 15
    pill_pts = [
        (pill_x + 8, pill_y),
        (pill_x + pill_w, pill_y),
        (pill_x + pill_w - 8, pill_y + pill_h),
        (pill_x, pill_y + pill_h)
    ]

    hud_draw = ImageDraw.Draw(hud_img)
    hud_draw.polygon(pill_pts, fill=(88, 28, 135, 195))
    # Inner hot top highlight bar inside pill
    hud_draw.polygon(
        [
            (pill_x + 8, pill_y + 1),
            (pill_x + pill_w - 2, pill_y + 1),
            (pill_x + pill_w - 5, pill_y + pill_h // 2),
            (pill_x + 4, pill_y + pill_h // 2)
        ],
        fill=(217, 70, 239, 75)
    )
    draw_glowing_polyline(
        hud_img,
        pill_pts,
        core_color=(250, 245, 255, 255),
        mid_color=(217, 70, 239, 240),
        outer_color=(168, 85, 247, 200),
        core_width=2,
        mid_width=5,
        outer_width=11,
        mid_blur=3,
        outer_blur=8,
        closed=True
    )

    # Center "MIFIK" inside pill
    mifik_bbox = hud_draw.textbbox((0, 0), "MIFIK", font=font_badge)
    m_tw = mifik_bbox[2] - mifik_bbox[0]
    m_th = mifik_bbox[3] - mifik_bbox[1]
    m_tx = pill_x + (pill_w - m_tw) // 2
    m_ty = pill_y + (pill_h - m_th) // 2 - 2

    draw_glowing_neon_text(
        hud_img,
        (m_tx, m_ty),
        "MIFIK",
        font_badge,
        core_color=(255, 255, 255, 255),
        rim_color=(245, 208, 254, 255),
        mid_glow_color=(217, 70, 239, 245),
        outer_bloom_color=(147, 51, 234, 220),
        shadow_offset=(1, 2),
        outer_radius=10,
        mid_radius=4,
        rim_radius=1
    )

    # -------------------------------------------------------------
    # UPGRADED 6-STAR MYTHIC RATING BAR (★★★★★★)
    # -------------------------------------------------------------
    stars_y = banner_y2 + 28
    stars_x = 54
    draw_mythic_stars(hud_img, stars_x, stars_y, num_stars=6, star_spacing=31)

    # -------------------------------------------------------------
    # UPGRADED CIRCULAR 'FX' MYTHIC MEDALLION (Bottom Right)
    # Blazing neon purple/magenta outer halo ring, dual concentric glowing rings, and glowing 'FX' monogram
    # -------------------------------------------------------------
    fx_cx = WIDTH - 80
    fx_cy = HEIGHT - 76
    fx_radius = 39

    med_bloom = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    mb_draw = ImageDraw.Draw(med_bloom)
    mb_draw.ellipse(
        [fx_cx - fx_radius - 4, fx_cy - fx_radius - 4, fx_cx + fx_radius + 4, fx_cy + fx_radius + 4],
        outline=(168, 85, 247, 240), width=10
    )
    mb_draw.ellipse(
        [fx_cx - fx_radius, fx_cy - fx_radius, fx_cx + fx_radius, fx_cy + fx_radius],
        outline=(217, 70, 239, 255), width=5
    )
    hud_img.alpha_composite(med_bloom.filter(ImageFilter.GaussianBlur(radius=9)))
    hud_img.alpha_composite(med_bloom.filter(ImageFilter.GaussianBlur(radius=3)))

    hud_draw = ImageDraw.Draw(hud_img)
    # Obsidian-violet medallion core
    hud_draw.ellipse(
        [fx_cx - fx_radius, fx_cy - fx_radius, fx_cx + fx_radius, fx_cy + fx_radius],
        fill=(14, 4, 28, 248), outline=(245, 208, 254, 255), width=3
    )
    # Inner concentric glowing gold-magenta ring
    hud_draw.ellipse(
        [fx_cx - fx_radius + 5, fx_cy - fx_radius + 5, fx_cx + fx_radius - 5, fx_cy + fx_radius - 5],
        outline=(254, 240, 138, 225), width=1
    )
    hud_draw.ellipse(
        [fx_cx - fx_radius + 8, fx_cy - fx_radius + 8, fx_cx + fx_radius - 8, fx_cy + fx_radius - 8],
        outline=(217, 70, 239, 195), width=1
    )

    fx_bbox = hud_draw.textbbox((0, 0), "FX", font=font_fx_logo)
    fx_tw = fx_bbox[2] - fx_bbox[0]
    fx_th = fx_bbox[3] - fx_bbox[1]
    draw_glowing_neon_text(
        hud_img,
        (fx_cx - fx_tw // 2, fx_cy - fx_th // 2 - 2),
        "FX",
        font_fx_logo,
        core_color=(255, 255, 255, 255),
        rim_color=(245, 208, 254, 255),
        mid_glow_color=(217, 70, 239, 245),
        outer_bloom_color=(147, 51, 234, 220),
        shadow_offset=(2, 2),
        outer_radius=11,
        mid_radius=5,
        rim_radius=2
    )

    # -------------------------------------------------------------
    # UPGRADED DOUBLE/TRIPLE BLAZING NEON PLASMA FRAME BORDER
    # -------------------------------------------------------------
    draw_mythic_plasma_frame(hud_img)

    final_card = Image.alpha_composite(card_bg, hud_img)

    if output_png_path:
        os.makedirs(os.path.dirname(output_png_path), exist_ok=True)
        final_card.save(output_png_path, "PNG", quality=98)
        print(f"-> Successfully saved Mythic card: {output_png_path}")

    return final_card


# Alias for seamless compatibility with callers expecting `composite_card`
composite_card = composite_mythic_card


def get_mythic_cards_meta(cutouts_dir="c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts"):
    return [
        {
            'id': 17,
            'name': 'SPETSNAZ GHOST',
            'rating': 100,
            'sub': 'KAR98K PHANTOM // LEVEL-3 APEX',
            'code': 'FX-17',
            'cutout': os.path.join(cutouts_dir, 'cutout_17.png')
        },
        {
            'id': 18,
            'name': 'MOONLIGHT RONIN',
            'rating': 100,
            'sub': 'SHADOW SAMURAI // ECLIPSE BLADE',
            'code': 'FX-18',
            'cutout': os.path.join(cutouts_dir, 'cutout_18.png')
        },
        {
            'id': 19,
            'name': 'SYNDICATE WARLORD',
            'rating': 100,
            'sub': 'THRONE OVERLORD // DUAL BERETTA',
            'code': 'FX-19',
            'cutout': os.path.join(cutouts_dir, 'cutout_19.png')
        }
    ]


def main():
    base_brain = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8"
    cutouts_dir = "c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts"
    dest_frontend = "c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/frontend/public/images/cards"

    cards_meta = get_mythic_cards_meta(cutouts_dir)

    target_ids = None
    preview_mode = "--preview-template" in sys.argv
    cli_args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if cli_args:
        try:
            target_ids = [int(arg) for arg in cli_args]
        except ValueError:
            pass

    for c in cards_meta:
        if target_ids is not None and c['id'] not in target_ids:
            continue

        if preview_mode:
            preview_path = os.path.join(cutouts_dir, f"mythic_template_preview_{c['id']}.png")
            composite_mythic_card(c, c['cutout'] if os.path.exists(c['cutout']) else None, preview_path)
            continue

        out_dest = os.path.join(dest_frontend, f"card_{str(c['id']).zfill(2)}.png")
        out_brain = os.path.join(base_brain, f"card_{str(c['id']).zfill(2)}.png")

        if not os.path.exists(c['cutout']):
            print(f"WARNING: Cutout file {c['cutout']} not found yet! Rendering template preview to {out_brain}...")
            res_card = composite_mythic_card(c, None, out_dest)
        else:
            res_card = composite_mythic_card(c, c['cutout'], out_dest)

        if os.path.exists(base_brain):
            res_card.save(out_brain, "PNG")
            print(f"-> Also copied to brain artifact: {out_brain}")


if __name__ == "__main__":
    main()
