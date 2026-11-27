"""
generate_epic_pubg_cards.py
Generates AAA Blazing Deep Pomegranate Crimson Red ('EPIK') PUBG Mobile Trading Cards (Cards 23 to 25):
- Blazing Deep Pomegranate Crimson Red ('to'q qizil anorrangda bo'lishi kerak, neon yorqin nur taratib turishi kerak')
- Cosmic abyssal pomegranate-obsidian base (#0A0104 -> #22030B -> #0D0105) with intense radial ruby-plasma core
- Visually surpasses both STANDART and MIFIK:
  * 4-Layer Imperial Crimson-Gold Plasma Frame + 4 Imperial Corner Armor Brackets + Top-Center Sovereign Apex Crown Crest
  * Blazing Crimson-Gold Neon Typography ('yozuvlar ham neon bo'lishi kerak')
  * Top-left Supreme Rating ('105'), 'EPIC // III' (III in blazing solar gold #FEF08A), and 'PUBG // SUPREME OP' crest badge
  * Right-side Vertical Blazing Neon Typography ('SUPREME SOVEREIGN' + 'FX TDM IMPERIAL // EPIK') in foreground HUD layer
  * Bottom Angled Imperial Nameplate with deep pomegranate-obsidian glass, triple glowing crimson-ruby-gold borders, & 'EPIK' pill
  * Upgraded 7-Star Supreme Rating Bar (★★★★★★★) with intense crimson bloom and white-gold (#FEF08A) hot centers
  * Upgraded Circular 'FX' Supreme Medallion & 9 Stacked Crimson-Gold Plasma Chevrons
- Card-Specific Rich Details & Extracted Elements for Card 23 (BLOOD RAVEN), Card 24 (EMERALD EMPRESS), and Card 25 (GOLDEN PHARAOH)
"""

import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'
import sys
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageChops

# Reuse core neon rendering & lightning helpers from generate_mythic_pubg_cards
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from generate_mythic_pubg_cards import (
    WIDTH, HEIGHT, FONT_AGENCY_BOLD, FONT_IMPACT,
    get_font, draw_glowing_neon_text, draw_glowing_polyline,
    generate_lightning_branch, apply_neon_rim_glow
)

# Epic Pomegranate-Crimson & Solar-Gold Palette
COL_POMEGRANATE_DEEP = (136, 19, 55)   # #881337
COL_CRIMSON_BLOOM = (190, 18, 60)      # #BE123C
COL_RUBY_LASER = (225, 29, 72)         # #E11D48
COL_NEON_CRIMSON = (255, 30, 86)       # #FF1E56
COL_ROSE_RIM = (253, 164, 175)         # #FDA4AF
COL_ROSE_HOT = (255, 228, 230)         # #FFE4E6
COL_WHITE_ROSE = (255, 241, 242)       # #FFF1F2
COL_SOLAR_GOLD = (253, 224, 71)        # #FDE047
COL_HOT_GOLD = (254, 240, 138)         # #FEF08A


def draw_crimson_text(
    canvas, pos, text, font,
    core_color=(255, 241, 242, 255),
    rim_color=(253, 164, 175, 255),
    mid_color=(255, 30, 86, 245),
    outer_color=(190, 18, 60, 225),
    shadow_offset=(2, 3), outer_r=14, mid_r=6, rim_r=2, stroke_w=0
):
    """Renders blazing pomegranate-crimson & solar-gold neon text with a deep #881337 fire halo."""
    draw_glowing_neon_text(
        canvas, pos, text, font,
        core_color=core_color,
        rim_color=rim_color,
        mid_glow_color=mid_color,
        outer_bloom_color=outer_color,
        shadow_offset=shadow_offset,
        outer_radius=outer_r,
        mid_radius=mid_r,
        rim_radius=rim_r,
        stroke_width=stroke_w
    )


def draw_crimson_lightning(canvas, x1, y1, x2, y2, rng, displace=36.0, branch_prob=0.40, gold_core=False):
    """Draws high-voltage pomegranate-crimson & solar-gold lightning bolts with plasma offshoots."""
    main_pts = generate_lightning_branch(x1, y1, x2, y2, rng, displace=displace, min_len=9.0)
    c_col = (254, 240, 138, 255) if gold_core else (255, 241, 242, 250)
    draw_glowing_polyline(
        canvas, main_pts,
        core_color=c_col,
        mid_color=(255, 30, 86, 235),
        outer_color=(190, 18, 60, 200),
        core_width=2, mid_width=6, outer_width=14, mid_blur=3, outer_blur=9
    )
    n_pts = len(main_pts)
    if n_pts > 6:
        for idx in range(2, n_pts - 2, max(2, n_pts // 5)):
            if rng.uniform(0, 1) < branch_prob:
                bx1, by1 = main_pts[idx]
                ang = math.atan2(y2 - y1, x2 - x1) + rng.uniform(-0.85, 0.85)
                blen = rng.uniform(45, 115)
                sub_pts = generate_lightning_branch(
                    bx1, by1, bx1 + math.cos(ang) * blen, by1 + math.sin(ang) * blen,
                    rng, displace=15.0, min_len=8.0
                )
                draw_glowing_polyline(
                    canvas, sub_pts,
                    core_color=(253, 164, 175, 220),
                    mid_color=(225, 29, 72, 180),
                    outer_color=(136, 19, 55, 140),
                    core_width=1, mid_width=3, outer_width=7, mid_blur=2, outer_blur=5
                )


def apply_epic_crimson_gold_rim_glow(cutout, intensity=0.92, gold_accent=0.45, suppress_crop_borders=True):
    """Applies a blazing Pomegranate-Crimson (#881337 / #FF1E56) & 24K Solar-Gold (#FDE047) dual rim glow."""
    wide_crimson = apply_neon_rim_glow(cutout, glow_color=(190, 18, 60), intensity=intensity * 0.90, blur_radius=14, suppress_crop_borders=suppress_crop_borders)
    mid_neon = apply_neon_rim_glow(cutout, glow_color=(255, 30, 86), intensity=intensity, blur_radius=6, suppress_crop_borders=suppress_crop_borders)
    hot_gold = apply_neon_rim_glow(cutout, glow_color=(253, 224, 71), intensity=intensity * gold_accent, blur_radius=2, suppress_crop_borders=suppress_crop_borders)
    hot_rose = apply_neon_rim_glow(cutout, glow_color=(255, 228, 230), intensity=intensity * 0.55, blur_radius=2, suppress_crop_borders=suppress_crop_borders)
    comp = Image.alpha_composite(wide_crimson, mid_neon)
    comp = Image.alpha_composite(comp, hot_rose)
    comp = Image.alpha_composite(comp, hot_gold)
    return comp


def draw_card23_blood_raven_atmosphere(bg, cutouts_dir="cutouts"):
    """
    Card 23 (BLOOD RAVEN):
    - Blazing Blood-Moon / Crimson Solar Eclipse halo behind the warrior's silver beak mask (cx=355, cy=240, r=135)
    - High-voltage crimson lightning bolts
    - Extracted `decor_23_ravens.png` enhanced with a fiery crimson-red outer aura
    - Procedural swirling crimson-edged raven feathers & ruby embers
    """
    rng = np.random.RandomState(2301)
    cx, cy, r_moon = 355, 240, 135

    # 1. Blazing Blood-Moon / Crimson Solar Eclipse Halo
    corona = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    c_draw = ImageDraw.Draw(corona)
    for r in range(int(r_moon * 2.15), r_moon - 15, -4):
        t = max(0.0, min(1.0, 1.0 - (r - r_moon) / float(r_moon * 1.15 + 1e-5)))
        alpha = int(185 * (t ** 1.6))
        col = (190, 18, 60, alpha) if r > r_moon * 1.3 else (255, 30, 86, alpha)
        c_draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
    bg.alpha_composite(corona.filter(ImageFilter.GaussianBlur(radius=12)))

    # Blood-Moon disc with eclipse dark crimson core & blazing solar-gold/ruby corona rim
    disc = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    d_draw = ImageDraw.Draw(disc)
    d_draw.ellipse([cx - r_moon, cy - r_moon, cx + r_moon, cy + r_moon], fill=(42, 4, 15, 235))
    # Inner blood crater glow
    for r_in in range(r_moon - 4, 20, -6):
        t_in = r_in / float(r_moon)
        d_draw.ellipse(
            [cx - r_in, cy - r_in, cx + r_in, cy + r_in],
            outline=(int(180 + 75 * t_in), int(15 + 20 * t_in), int(45 + 35 * t_in), int(110 * t_in)), width=3
        )
    bg.alpha_composite(disc.filter(ImageFilter.GaussianBlur(radius=3)))

    # Blazing Eclipse Rim Ring
    rim_pts = [(cx + math.cos(a * math.pi / 36) * r_moon, cy + math.sin(a * math.pi / 36) * r_moon) for a in range(73)]
    draw_glowing_polyline(
        bg, rim_pts,
        core_color=(254, 240, 138, 250),
        mid_color=(255, 30, 86, 240),
        outer_color=(190, 18, 60, 210),
        core_width=3, mid_width=8, outer_width=18, mid_blur=4, outer_blur=11, closed=True
    )

    # 2. High-voltage Crimson Lightning Bolts
    draw_crimson_lightning(bg, 45, 90, cx - 75, cy + 40, rng, displace=34.0, branch_prob=0.45, gold_core=True)
    draw_crimson_lightning(bg, WIDTH - 45, 85, cx + 85, cy + 35, rng, displace=34.0, branch_prob=0.45, gold_core=True)
    draw_crimson_lightning(bg, 65, 580, 240, 420, rng, displace=26.0, branch_prob=0.35)
    draw_crimson_lightning(bg, WIDTH - 65, 560, WIDTH - 230, 400, rng, displace=26.0, branch_prob=0.35)

    # 3. Layer `decor_23_ravens.png` with fiery crimson-red outer aura
    ravens_path = os.path.join(cutouts_dir, "decor_23_ravens.png")
    if os.path.exists(ravens_path):
        ravens = Image.open(ravens_path).convert("RGBA").resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
        r_aura_wide = apply_neon_rim_glow(ravens, glow_color=(190, 18, 60), intensity=1.15, blur_radius=12, suppress_crop_borders=False)
        r_aura_mid = apply_neon_rim_glow(ravens, glow_color=(255, 30, 86), intensity=1.20, blur_radius=5, suppress_crop_borders=False)
        r_aura_hot = apply_neon_rim_glow(ravens, glow_color=(253, 164, 175), intensity=0.95, blur_radius=2, suppress_crop_borders=False)
        bg.alpha_composite(r_aura_wide)
        bg.alpha_composite(r_aura_mid)
        bg.alpha_composite(r_aura_hot)
        bg.alpha_composite(ravens)

    # 4. Procedural Swirling Crimson-Edged Raven Feathers
    feather_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    f_draw = ImageDraw.Draw(feather_layer)
    feather_specs = [
        (95, 290, 38, -28), (145, 450, 44, 22), (82, 620, 36, -35),
        (615, 210, 42, 32), (635, 390, 46, -24), (595, 535, 38, 18),
        (215, 130, 32, -15), (510, 125, 34, 25)
    ]
    for fx, fy, flen, fang in feather_specs:
        rad = math.radians(fang)
        cos_a, sin_a = math.cos(rad), math.sin(rad)
        w = flen * 0.28
        pts = [
            (fx - cos_a * flen * 0.5, fy - sin_a * flen * 0.5),
            (fx - sin_a * w, fy + cos_a * w),
            (fx + cos_a * flen * 0.5, fy + sin_a * flen * 0.5),
            (fx + sin_a * w, fy - cos_a * w)
        ]
        f_draw.polygon(pts, fill=(24, 3, 10, 230), outline=(255, 30, 86, 240), width=2)
        f_draw.line([pts[0], pts[2]], fill=(253, 224, 71, 210), width=1)
    bg.alpha_composite(feather_layer.filter(ImageFilter.GaussianBlur(radius=2)))
    bg.alpha_composite(feather_layer)


def draw_card24_emerald_empress_atmosphere(bg):
    """
    Card 24 (EMERALD EMPRESS):
    - Luxury Imperial Penthouse / Royal Velvet Throne backdrop: glowing pomegranate-crimson & gold faceted diamond lattice
    - Radiant Imperial Crown & Rose-Ruby Halo behind her spiky blonde hair (cx=350, cy=215)
    - High-voltage crimson-gold lightning arcs
    - Floating faceted Ruby & Emerald crystal shards
    """
    rng = np.random.RandomState(2402)
    cx, cy = 350, 215

    # 1. Glowing Pomegranate-Crimson & Gold Faceted Diamond Lattice
    lat_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    l_draw = ImageDraw.Draw(lat_layer)
    spacing = 62
    for row in range(1, 10):
        ly = row * spacing
        for col in range(1, 12):
            lx = col * spacing
            dist_c = math.hypot(lx - cx, ly - 310)
            if dist_c < 330:
                alpha = int(max(0, (1.0 - dist_c / 330.0) * 75))
                d_pts = [(lx, ly - 28), (lx + 28, ly), (lx, ly + 28), (lx - 28, ly)]
                l_draw.polygon(d_pts, outline=(225, 29, 72, alpha), width=1)
                l_draw.ellipse([lx - 2, ly - 2, lx + 2, ly + 2], fill=(253, 224, 71, int(alpha * 1.5)))
    bg.alpha_composite(lat_layer)

    # 2. Radiant Rose-Ruby Halo & Imperial Sovereign Crown behind her spiky blonde hair
    halo_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    r_halo = 155
    halo_pts = [(cx + math.cos(i * math.pi / 36) * r_halo, cy + math.sin(i * math.pi / 36) * r_halo) for i in range(73)]
    draw_glowing_polyline(
        halo_layer, halo_pts,
        core_color=(255, 228, 230, 235),
        mid_color=(255, 30, 86, 210),
        outer_color=(190, 18, 60, 180),
        core_width=3, mid_width=8, outer_width=18, mid_blur=4, outer_blur=10, closed=True
    )

    # Imperial Sovereign Crown above/behind her spiky blonde hair
    crown_y = 92
    crown_pts = [
        (cx - 120, crown_y + 42),
        (cx - 142, crown_y - 10),
        (cx - 72, crown_y + 18),
        (cx, crown_y - 38),
        (cx + 72, crown_y + 18),
        (cx + 142, crown_y - 10),
        (cx + 120, crown_y + 42)
    ]
    draw_glowing_polyline(
        halo_layer, crown_pts,
        core_color=(254, 240, 138, 255),
        mid_color=(255, 30, 86, 235),
        outer_color=(190, 18, 60, 200),
        core_width=3, mid_width=7, outer_width=15, mid_blur=3, outer_blur=9, closed=True
    )
    h_draw = ImageDraw.Draw(halo_layer)
    for jx, jy in [(cx - 142, crown_y - 10), (cx, crown_y - 38), (cx + 142, crown_y - 10)]:
        h_draw.polygon([(jx, jy - 9), (jx + 7, jy), (jx, jy + 9), (jx - 7, jy)], fill=(254, 240, 138, 255), outline=(255, 30, 86, 255))
    bg.alpha_composite(halo_layer)

    # 3. High-voltage Crimson-Gold Lightning Arcs
    draw_crimson_lightning(bg, 50, 115, cx - 105, cy + 45, rng, displace=30.0, branch_prob=0.4, gold_core=True)
    draw_crimson_lightning(bg, WIDTH - 50, 115, cx + 105, cy + 45, rng, displace=30.0, branch_prob=0.4, gold_core=True)

    # 4. Floating Faceted Ruby & Emerald Crystal Shards
    shard_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    s_draw = ImageDraw.Draw(shard_layer)
    shards = [
        (88, 255, 22, "ruby"), (632, 235, 24, "emerald"),
        (72, 395, 18, "emerald"), (648, 385, 20, "ruby"),
        (145, 135, 16, "ruby"), (565, 130, 17, "emerald")
    ]
    for sx, sy, sr, stype in shards:
        pts = [(sx, sy - sr * 1.35), (sx + sr * 0.78, sy), (sx, sy + sr * 1.35), (sx - sr * 0.78, sy)]
        if stype == "ruby":
            fill_c, rim_c = (225, 29, 72, 230), (255, 228, 230, 255)
        else:
            fill_c, rim_c = (16, 185, 129, 225), (167, 243, 208, 255)
        s_draw.polygon(pts, fill=fill_c, outline=rim_c, width=2)
        s_draw.line([(sx, sy - sr * 1.35), (sx, sy + sr * 1.35)], fill=rim_c, width=1)
        s_draw.line([(sx - sr * 0.78, sy), (sx + sr * 0.78, sy)], fill=(254, 240, 138, 200), width=1)
    bg.alpha_composite(shard_layer.filter(ImageFilter.GaussianBlur(radius=4)))
    bg.alpha_composite(shard_layer)


def draw_card25_golden_pharaoh_atmosphere(bg, cutouts_dir="cutouts"):
    """
    Card 25 (GOLDEN PHARAOH):
    - Sacred Winged Sun of Ra (`decor_25_wings.png` cropped & scaled to ~420px wide at cx=365, y=26) with blazing crimson-gold halo
    - Glowing Egyptian Sacred Geometry (Eye of Horus / Solar Scarab octagonal seal & hieroglyphic light columns)
    - High-voltage crimson-gold lightning bolts + golden desert sand mist at the bottom
    """
    rng = np.random.RandomState(2503)
    cx, cy = 365, 345

    # 1. Glowing Egyptian Sacred Geometry (Octagonal Solar Seal + Hieroglyphic Light Columns)
    geo_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    g_draw = ImageDraw.Draw(geo_layer)
    r_seal = 250
    for rot_offset in (0.0, math.pi / 8.0):
        oct_pts = [
            (cx + math.cos(i * math.pi / 4.0 + rot_offset) * r_seal,
             cy + math.sin(i * math.pi / 4.0 + rot_offset) * r_seal)
            for i in range(8)
        ]
        draw_glowing_polyline(
            geo_layer, oct_pts,
            core_color=(254, 240, 138, 215),
            mid_color=(255, 30, 86, 185),
            outer_color=(190, 18, 60, 150),
            core_width=2, mid_width=6, outer_width=13, mid_blur=3, outer_blur=8, closed=True
        )

    # Vertical Hieroglyphic Light Columns on Left & Right
    for col_x in (74, WIDTH - 74):
        g_draw.line([(col_x, 120), (col_x, 680)], fill=(253, 224, 71, 95), width=2)
        for hy in range(150, 660, 44):
            g_draw.rectangle([col_x - 10, hy - 8, col_x + 10, hy + 8], outline=(255, 30, 86, 145), width=1)
            g_draw.ellipse([col_x - 3, hy - 3, col_x + 3, hy + 3], fill=(254, 240, 138, 195))
    bg.alpha_composite(geo_layer)

    # 2. Extracted `decor_25_wings.png` (Winged Sun Disk of Ra) crowning the Pharaoh at cx=365, y=26
    wings_path = os.path.join(cutouts_dir, "decor_25_wings.png")
    if os.path.exists(wings_path):
        w_src = Image.open(wings_path).convert("RGBA")
        wbbox = w_src.getbbox()
        if wbbox:
            w_src = w_src.crop(wbbox)
        target_w = 428
        w_scale = target_w / float(w_src.width)
        target_h = max(1, int(w_src.height * w_scale))
        w_resized = w_src.resize((target_w, target_h), Image.Resampling.LANCZOS)
        w_resized = ImageEnhance.Contrast(w_resized).enhance(1.25)

        wx = cx - target_w // 2
        wy = 26
        w_crimson = apply_neon_rim_glow(w_resized, glow_color=(255, 30, 86), intensity=1.10, blur_radius=12, suppress_crop_borders=False)
        w_gold = apply_neon_rim_glow(w_resized, glow_color=(253, 224, 71), intensity=1.05, blur_radius=4, suppress_crop_borders=False)
        bg.alpha_composite(w_crimson, (wx, wy))
        bg.alpha_composite(w_gold, (wx, wy))
        bg.alpha_composite(w_resized, (wx, wy))

    # 3. High-voltage Crimson-Gold Lightning Bolts
    draw_crimson_lightning(bg, 55, 110, 225, 310, rng, displace=32.0, branch_prob=0.45, gold_core=True)
    draw_crimson_lightning(bg, WIDTH - 55, 110, WIDTH - 225, 310, rng, displace=32.0, branch_prob=0.45, gold_core=True)

    # 4. Golden-Crimson Desert Sand Mist at the Bottom
    yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
    sand_falloff = np.exp(-((yy - 780.0) / 145.0) ** 2) * np.clip(1.0 - np.abs(xx - WIDTH * 0.5) / 420.0, 0.2, 1.0)
    sand_arr = np.zeros((HEIGHT, WIDTH, 4), dtype=np.uint8)
    sand_arr[:, :, 0] = 245
    sand_arr[:, :, 1] = 158
    sand_arr[:, :, 2] = 66
    sand_arr[:, :, 3] = np.clip(sand_falloff * 105.0, 0, 255).astype(np.uint8)
    bg.alpha_composite(Image.fromarray(sand_arr, mode="RGBA").filter(ImageFilter.GaussianBlur(radius=14)))


def create_epic_pubg_background(card_idx, cutouts_dir="cutouts"):
    """
    Generates the Blazing Deep Pomegranate Crimson Red ('EPIK') cyber-imperial background:
    - Cosmic abyssal pomegranate-obsidian base (#0A0104 -> #22030B -> #0D0105)
    - Intense radial pomegranate-crimson & ruby-plasma core (#881337 -> #BE123C -> #E11D48 -> #FF1E56 -> #FDA4AF)
    - Perspective pomegranate-crimson & gold laser grid in bottom half (horizon_y = int(HEIGHT * 0.44))
    - Card-specific rich atmospheric elements + sovereign solar-gold (#FDE047) & ruby sparks
    """
    yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
    t_vert = yy / float(HEIGHT)

    # 1. Cosmic abyssal pomegranate-obsidian vertical gradient (#0A0104 -> #22030B -> #0D0105)
    base_arr = np.zeros((HEIGHT, WIDTH, 4), dtype=np.uint8)
    s_curve = np.sin(t_vert * math.pi)
    base_arr[:, :, 0] = np.clip(10 + 24 * s_curve, 0, 255).astype(np.uint8)
    base_arr[:, :, 1] = np.clip(1 + 3 * s_curve, 0, 255).astype(np.uint8)
    base_arr[:, :, 2] = np.clip(4 + 7 * s_curve, 0, 255).astype(np.uint8)
    base_arr[:, :, 3] = 255
    bg = Image.fromarray(base_arr, mode="RGBA")

    # 2. Intense Radial Pomegranate-Crimson & Ruby-Plasma Core
    center_x, center_y = WIDTH // 2, int(HEIGHT * 0.39)
    radius_max = int(WIDTH * 0.86)
    dist = np.hypot(xx - center_x, (yy - center_y) * 0.86)
    t_rad = np.clip(1.0 - dist / float(radius_max), 0.0, 1.0)

    rad_arr = np.zeros((HEIGHT, WIDTH, 4), dtype=np.uint8)
    r_p = np.clip(136 * (t_rad ** 0.75) + 119 * (t_rad ** 1.9), 0, 255)
    g_p = np.clip(14 * (t_rad ** 0.9) + 145 * (t_rad ** 3.2), 0, 255)
    b_p = np.clip(48 * (t_rad ** 0.85) + 125 * (t_rad ** 2.6), 0, 255)
    a_p = np.clip(215 * (t_rad ** 1.35), 0, 255)
    rad_arr[:, :, 0] = r_p.astype(np.uint8)
    rad_arr[:, :, 1] = g_p.astype(np.uint8)
    rad_arr[:, :, 2] = b_p.astype(np.uint8)
    rad_arr[:, :, 3] = a_p.astype(np.uint8)
    bg = Image.alpha_composite(bg, Image.fromarray(rad_arr, mode="RGBA"))

    # 3. Perspective Pomegranate-Crimson & Gold Laser Grid in Bottom Half
    grid_img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    grid_draw = ImageDraw.Draw(grid_img)
    horizon_y = int(HEIGHT * 0.44)

    draw_glowing_polyline(
        grid_img, [(20, horizon_y), (WIDTH - 20, horizon_y)],
        core_color=(254, 240, 138, 175),
        mid_color=(255, 30, 86, 150),
        outer_color=(190, 18, 60, 110),
        core_width=2, mid_width=6, outer_width=14, mid_blur=4, outer_blur=10
    )

    vp_x, vp_y = WIDTH // 2, horizon_y
    for angle_deg in range(-76, 77, 10):
        rad = math.radians(angle_deg)
        x2 = vp_x + math.sin(rad) * 960
        y2 = vp_y + math.cos(rad) * 960
        col = (253, 224, 71, 55) if angle_deg % 20 == 0 else (255, 30, 86, 68)
        grid_draw.line([(vp_x, vp_y), (x2, y2)], fill=col, width=1)

    for i in range(1, 16):
        y_pos = horizon_y + int((i / 15.0) ** 1.75 * (HEIGHT - horizon_y))
        alpha = int(32 + 78 * (i / 15.0))
        col = (255, 30, 86, alpha) if i % 3 != 0 else (253, 224, 71, int(alpha * 0.85))
        grid_draw.line([(0, y_pos), (WIDTH, y_pos)], fill=col, width=1)

    bg = Image.alpha_composite(bg, grid_img.filter(ImageFilter.GaussianBlur(radius=3)))
    bg = Image.alpha_composite(bg, grid_img)

    # 4. Card-Specific Rich Details
    if card_idx == 23:
        draw_card23_blood_raven_atmosphere(bg, cutouts_dir)
    elif card_idx == 24:
        draw_card24_emerald_empress_atmosphere(bg)
    elif card_idx == 25:
        draw_card25_golden_pharaoh_atmosphere(bg, cutouts_dir)

    # 5. Diagonal Crimson Laser Beams & Blazing Ruby / Solar-Gold Sparks
    beam_img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    beam_draw = ImageDraw.Draw(beam_img)
    for offset in range(-200, WIDTH + 400, 140):
        beam_draw.line([(offset, 0), (offset - 280, HEIGHT)], fill=(255, 30, 86, 28), width=2)
        beam_draw.line([(offset + 4, 0), (offset - 276, HEIGHT)], fill=(190, 18, 60, 18), width=5)
    bg = Image.alpha_composite(bg, beam_img)

    rng_part = np.random.RandomState(200 + card_idx * 29)
    part_img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    part_draw = ImageDraw.Draw(part_img)
    for _ in range(110):
        px = rng_part.randint(22, WIDTH - 22)
        py = rng_part.randint(40, HEIGHT - 90)
        pr = rng_part.uniform(1.4, 4.4)
        pa = rng_part.randint(105, 250)
        roll = rng_part.rand()
        if roll < 0.48:
            col = (255, 30, 86, pa)    # Neon Crimson
        elif roll < 0.75:
            col = (225, 29, 72, pa)    # Pomegranate Ruby
        else:
            col = (253, 224, 71, pa)   # Sovereign Solar-Gold Spark
        part_draw.ellipse([px - pr * 2.8, py - pr * 2.8, px + pr * 2.8, py + pr * 2.8], fill=(col[0], col[1], col[2], int(pa * 0.34)))
        part_draw.ellipse([px - pr, py - pr, px + pr, py + pr], fill=col)
        if pr > 2.3:
            part_draw.ellipse([px - pr * 0.45, py - pr * 0.45, px + pr * 0.45, py + pr * 0.45], fill=(255, 255, 255, min(255, int(pa * 1.1))))

    bg = Image.alpha_composite(bg, part_img)
    return bg


def draw_epic_chevrons(hud_img):
    """9 Stacked Crimson-Gold Plasma Chevrons on the left with Gaussian pomegranate bloom & solar-gold laser edges."""
    chevron_start_y = int(HEIGHT * 0.76)
    chevron_spacing = 38

    bloom_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    b_draw = ImageDraw.Draw(bloom_layer)
    crisp_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    c_draw = ImageDraw.Draw(crisp_layer)

    for i in range(9):
        cy = chevron_start_y - i * chevron_spacing
        alpha = int(120 + i * 16)
        pts = [(28, cy + 18), (96, cy), (164, cy + 18), (164, cy + 28), (96, cy + 10), (28, cy + 28)]
        b_draw.polygon(pts, fill=(225, 29, 72, int(alpha * 0.80)))
        b_draw.line([(28, cy + 18), (96, cy), (164, cy + 18)], fill=(255, 30, 86, alpha), width=7)

        c_draw.polygon(pts, fill=(136, 19, 55, int(alpha * 0.58)))
        top_col = (254, 240, 138, min(255, alpha + 30)) if i % 2 == 0 else (255, 228, 230, min(255, alpha + 30))
        c_draw.line([(28, cy + 18), (96, cy), (164, cy + 18)], fill=top_col, width=3)
        c_draw.line([(28, cy + 28), (96, cy + 10), (164, cy + 28)], fill=(255, 30, 86, int(alpha * 0.90)), width=2)

    hud_img.alpha_composite(bloom_layer.filter(ImageFilter.GaussianBlur(radius=8)))
    hud_img.alpha_composite(bloom_layer.filter(ImageFilter.GaussianBlur(radius=3)))
    hud_img.alpha_composite(crisp_layer)


def draw_epic_7_stars(hud_img, stars_x, stars_y, num_stars=7, star_spacing=27):
    """
    Upgraded 7-Star Supreme Rating Bar (★★★★★★★):
    7 blazing Pomegranate-Crimson & Solar-Gold Imperial Stars with intense crimson outer bloom and #FEF08A hot centers.
    """
    bloom_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    b_draw = ImageDraw.Draw(bloom_layer)
    core_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    c_draw = ImageDraw.Draw(core_layer)

    for s in range(num_stars):
        sx = stars_x + s * star_spacing
        sy = stars_y
        r_outer, r_inner = 12.6, 5.6
        star_pts, inner_pts = [], []
        for i in range(10):
            ang = i * math.pi / 5.0 - math.pi / 2.0
            r = r_outer if i % 2 == 0 else r_inner
            star_pts.append((sx + r * math.cos(ang), sy + r * math.sin(ang)))
            rc = r * 0.60
            inner_pts.append((sx + rc * math.cos(ang), sy + rc * math.sin(ang)))

        b_draw.polygon(star_pts, fill=(255, 30, 86, 255), outline=(190, 18, 60, 255), width=4)
        c_draw.polygon(star_pts, fill=(225, 29, 72, 255), outline=(253, 224, 71, 255), width=2)
        c_draw.polygon(inner_pts, fill=(254, 240, 138, 255))
        c_draw.ellipse([sx - 2.2, sy - 2.2, sx + 2.2, sy + 2.2], fill=(255, 255, 255, 255))

    hud_img.alpha_composite(bloom_layer.filter(ImageFilter.GaussianBlur(radius=9)))
    hud_img.alpha_composite(bloom_layer.filter(ImageFilter.GaussianBlur(radius=3)))
    hud_img.alpha_composite(core_layer)


def draw_epic_imperial_frame(hud_img):
    """
    Upgraded 4-Layer Imperial Crimson-Gold Plasma Frame:
    - Outer chamfered frame with intense multi-pass Gaussian pomegranate-crimson bloom
    - Secondary inner ruby-gold laser border + third circuit trace border + fourth corner filigree
    - 4 Imperial Corner Armor Brackets with glowing solar-gold & ruby diamond jewels (◆)
    - Top-Center Sovereign Apex Crown / Winged Ruby Crest integrated into top frame border (x=360, y=8..34)
    """
    outer_pts = [(22, 10), (WIDTH - 22, 10), (WIDTH - 10, 22), (WIDTH - 10, HEIGHT - 22),
                 (WIDTH - 22, HEIGHT - 10), (22, HEIGHT - 10), (10, HEIGHT - 22), (10, 22)]
    inner_pts = [(28, 18), (WIDTH - 28, 18), (WIDTH - 18, 28), (WIDTH - 18, HEIGHT - 28),
                 (WIDTH - 28, HEIGHT - 18), (28, HEIGHT - 18), (18, HEIGHT - 28), (18, 28)]
    third_pts = [(34, 24), (WIDTH - 34, 24), (WIDTH - 24, 34), (WIDTH - 24, HEIGHT - 34),
                 (WIDTH - 34, HEIGHT - 24), (34, HEIGHT - 24), (24, HEIGHT - 34), (24, 34)]

    # Layer 1: Outer Pomegranate-Crimson Plasma Frame
    draw_glowing_polyline(
        hud_img, outer_pts,
        core_color=(255, 228, 230, 255),
        mid_color=(255, 30, 86, 250),
        outer_color=(159, 18, 57, 230),
        core_width=4, mid_width=10, outer_width=22, mid_blur=5, outer_blur=14, closed=True
    )

    # Layer 2: Secondary Inner Ruby-Gold Laser Border
    draw_glowing_polyline(
        hud_img, inner_pts,
        core_color=(254, 240, 138, 240),
        mid_color=(225, 29, 72, 205),
        outer_color=(136, 19, 55, 165),
        core_width=2, mid_width=5, outer_width=10, mid_blur=3, outer_blur=7, closed=True
    )

    frame_draw = ImageDraw.Draw(hud_img)
    # Layer 3 & 4: Circuit Trace Border + Gold Micro-Trim
    frame_draw.polygon(third_pts, outline=(253, 224, 71, 130), width=1)

    # 4 Imperial Corner Armor Brackets with Solar-Gold & Ruby Diamond Jewels
    corners = [
        ([(10, 10), (40, 10), (10, 40)], [(14, 62), (14, 26), (26, 14), (66, 14)], (24, 24)),
        ([(WIDTH - 10, 10), (WIDTH - 40, 10), (WIDTH - 10, 40)], [(WIDTH - 14, 62), (WIDTH - 14, 26), (WIDTH - 26, 14), (WIDTH - 66, 14)], (WIDTH - 24, 24)),
        ([(10, HEIGHT - 10), (40, HEIGHT - 10), (10, HEIGHT - 40)], [(14, HEIGHT - 62), (14, HEIGHT - 26), (26, HEIGHT - 14), (66, HEIGHT - 14)], (24, HEIGHT - 24)),
        ([(WIDTH - 10, HEIGHT - 10), (WIDTH - 40, HEIGHT - 10), (WIDTH - 10, HEIGHT - 40)], [(WIDTH - 14, HEIGHT - 62), (WIDTH - 14, HEIGHT - 26), (WIDTH - 26, HEIGHT - 14), (WIDTH - 66, HEIGHT - 14)], (WIDTH - 24, HEIGHT - 24)),
    ]
    for tri_pts, b_pts, (nx, ny) in corners:
        frame_draw.polygon(tri_pts, fill=(190, 18, 60, 255), outline=(254, 240, 138, 255), width=1)
        draw_glowing_polyline(
            hud_img, b_pts,
            core_color=(254, 240, 138, 255),
            mid_color=(255, 30, 86, 235),
            outer_color=(159, 18, 57, 195),
            core_width=2, mid_width=5, outer_width=10, mid_blur=2, outer_blur=6
        )
        frame_draw.polygon([(nx, ny - 6), (nx + 6, ny), (nx, ny + 6), (nx - 6, ny)], fill=(254, 240, 138, 255), outline=(255, 30, 86, 255))
        frame_draw.polygon([(nx, ny - 3), (nx + 3, ny), (nx, ny + 3), (nx - 3, ny)], fill=(225, 29, 72, 255))

    # Top-Center Sovereign Apex Crown / Winged Ruby Crest (x=360, y=8..34)
    cx = WIDTH // 2
    wing_pts = [
        (cx - 88, 14), (cx - 42, 14), (cx - 24, 26), (cx, 34),
        (cx + 24, 26), (cx + 42, 14), (cx + 88, 14),
        (cx + 52, 8), (cx - 52, 8)
    ]
    frame_draw.polygon(wing_pts, fill=(45, 5, 18, 250))
    draw_glowing_polyline(
        hud_img, wing_pts,
        core_color=(254, 240, 138, 255),
        mid_color=(255, 30, 86, 245),
        outer_color=(190, 18, 60, 215),
        core_width=2, mid_width=5, outer_width=11, mid_blur=3, outer_blur=7, closed=True
    )
    # Center Ruby & Gold Apex Jewel inside the Top Crest
    frame_draw.polygon([(cx, 9), (cx + 12, 20), (cx, 31), (cx - 12, 20)], fill=(255, 30, 86, 255), outline=(254, 240, 138, 255), width=2)
    frame_draw.polygon([(cx, 14), (cx + 5, 20), (cx, 26), (cx - 5, 20)], fill=(254, 240, 138, 255))


def composite_epic_card(card_data, cutout_path=None, output_png_path=None):
    """Composites a complete 720x1020 Epic ('EPIK') Blazing Pomegranate-Crimson PUBG Card."""
    card_idx = card_data.get('id', 23)
    name = card_data.get('name', 'BLOOD RAVEN')
    rating = card_data.get('rating', 105)
    sub = card_data.get('sub', 'BLOOD RAVEN X-SUIT // CRIMSON STORM')

    cutouts_dir = os.path.dirname(cutout_path) if cutout_path else "cutouts"
    print(f"=== Compositing EPIC ('EPIK') PUBG Card #{card_idx}: {name} (Rating {rating}) ===")

    card_bg = create_epic_pubg_background(card_idx, cutouts_dir)

    # Composite Character Cutout
    if cutout_path and os.path.exists(cutout_path):
        char_cutout = Image.open(cutout_path).convert("RGBA")
        cbbox = char_cutout.getbbox()
        if cbbox:
            char_cutout = char_cutout.crop(cbbox)
        cw, ch = char_cutout.size

        if card_idx == 23:
            # Blood Raven: horns/plumes at y~48, armored boots/rock base anchoring behind bottom nameplate at y~905
            target_h = 857
            scale = target_h / float(ch)
            new_w, new_h = int(cw * scale), target_h
            char_x, char_y = (WIDTH - new_w) // 2 + 12, 48
            char_resized = char_cutout.resize((new_w, new_h), Image.Resampling.LANCZOS)
            char_resized = ImageEnhance.Contrast(char_resized).enhance(1.16)
            char_resized = ImageEnhance.Sharpness(char_resized).enhance(1.24)

            # Feather bottom-right cape edge where it touches the original canvas boundary
            c_arr = np.array(char_resized, dtype=np.float32)
            cy_g, cx_g = np.mgrid[0:new_h, 0:new_w].astype(np.float32)
            nx, ny = cx_g / float(max(1, new_w - 1)), cy_g / float(max(1, new_h - 1))
            right_fade = np.where(ny > 0.55, np.clip((1.0 - nx) / 0.06, 0.0, 1.0) ** 1.2, 1.0)
            bot_fade = np.clip((1.0 - ny) / 0.05, 0.0, 1.0) ** 1.2
            c_arr[:, :, 3] = np.clip(c_arr[:, :, 3] * right_fade * bot_fade, 0, 255)
            char_resized = Image.fromarray(c_arr.astype(np.uint8), mode="RGBA")

            rim_glow = apply_epic_crimson_gold_rim_glow(char_resized, intensity=0.95, gold_accent=0.45, suppress_crop_borders=True)
            card_bg.alpha_composite(rim_glow, (char_x, char_y))
            card_bg.alpha_composite(char_resized, (char_x, char_y))

        elif card_idx == 24:
            # Emerald Empress: span inner card width (new_w=668, new_h=845, char_x=26, char_y=66)
            new_w, new_h = 668, 845
            char_x, char_y = 26, 66
            char_resized = char_cutout.resize((new_w, new_h), Image.Resampling.LANCZOS)
            char_resized = ImageEnhance.Contrast(char_resized).enhance(1.15)
            char_resized = ImageEnhance.Sharpness(char_resized).enhance(1.22)

            c_arr = np.array(char_resized, dtype=np.float32)
            cy_g, cx_g = np.mgrid[0:new_h, 0:new_w].astype(np.float32)
            nx, ny = cx_g / float(max(1, new_w - 1)), cy_g / float(max(1, new_h - 1))
            side_w = np.where(ny < 0.35, 0.08, 0.045)
            left_fade = np.clip(nx / side_w, 0.0, 1.0) ** 1.25
            right_fade = np.clip((1.0 - nx) / side_w, 0.0, 1.0) ** 1.25
            bot_fade = np.clip((1.0 - ny) / 0.07, 0.0, 1.0) ** 1.2
            c_arr[:, :, 3] = np.clip(c_arr[:, :, 3] * left_fade * right_fade * bot_fade, 0, 255)
            char_resized = Image.fromarray(c_arr.astype(np.uint8), mode="RGBA")

            # Top-contour blazing crimson-gold rim glow around spiky blonde hair and royal burgundy throne backrest
            rim_glow = apply_epic_crimson_gold_rim_glow(char_resized, intensity=0.96, gold_accent=0.55, suppress_crop_borders=True)
            rg_arr = np.array(rim_glow, dtype=np.float32)
            top_mask = np.clip((0.46 - ny) / 0.14, 0.0, 1.0) * np.clip(nx / 0.08, 0.0, 1.0) * np.clip((1.0 - nx) / 0.08, 0.0, 1.0)
            rg_arr[:, :, 3] = np.clip(rg_arr[:, :, 3] * top_mask, 0, 255)
            rim_glow = Image.fromarray(rg_arr.astype(np.uint8), mode="RGBA")

            card_bg.alpha_composite(rim_glow, (char_x, char_y))
            card_bg.alpha_composite(char_resized, (char_x, char_y))

        elif card_idx == 25:
            # Golden Pharaoh + Golden Hieroglyphic Throne + Anubis Jackal Staff + Stone Pharaoh Head (target_h=795, char_y=92)
            target_h = 795
            scale = target_h / float(ch)
            new_w, new_h = int(cw * scale), target_h
            char_x, char_y = (WIDTH - new_w) // 2 + 8, 92
            char_resized = char_cutout.resize((new_w, new_h), Image.Resampling.LANCZOS)
            char_resized = ImageEnhance.Contrast(char_resized).enhance(1.18)
            char_resized = ImageEnhance.Sharpness(char_resized).enhance(1.25)

            rim_glow = apply_epic_crimson_gold_rim_glow(char_resized, intensity=0.98, gold_accent=0.75, suppress_crop_borders=False)
            card_bg.alpha_composite(rim_glow, (char_x, char_y))
            card_bg.alpha_composite(char_resized, (char_x, char_y))

    # 3. Foreground HUD Overlay Layer
    hud_img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))

    # 3a. 9 Stacked Crimson-Gold Plasma Chevrons (Left)
    draw_epic_chevrons(hud_img)

    # 3b. Right-Side Vertical Blazing Neon Typography in foreground HUD layer so it stays crisp and unclipped
    vert_w, vert_h = HEIGHT, 240
    vert_text_img = Image.new("RGBA", (vert_w, vert_h), (0, 0, 0, 0))
    font_vert_large = get_font(FONT_AGENCY_BOLD, 64, FONT_IMPACT)
    font_vert_small = get_font(FONT_AGENCY_BOLD, 29, FONT_IMPACT)

    draw_crimson_text(
        vert_text_img, (235, 24), "SUPREME SOVEREIGN", font_vert_large,
        core_color=(255, 241, 242, 248), rim_color=(253, 164, 175, 255),
        mid_color=(255, 30, 86, 235), outer_color=(190, 18, 60, 205),
        shadow_offset=(2, 2), outer_r=13, mid_r=5, rim_r=2
    )
    draw_crimson_text(
        vert_text_img, (238, 102), "FX TDM IMPERIAL // EPIK", font_vert_small,
        core_color=(254, 240, 138, 245), rim_color=(253, 164, 175, 245),
        mid_color=(225, 29, 72, 220), outer_color=(136, 19, 55, 190),
        shadow_offset=(1, 2), outer_r=9, mid_r=4, rim_r=1
    )
    hud_img.alpha_composite(vert_text_img.rotate(90, expand=True), (WIDTH - 170, 0))

    # Fonts
    font_rating = get_font(FONT_IMPACT, 80, FONT_AGENCY_BOLD)
    font_stage_lbl = get_font(FONT_AGENCY_BOLD, 24, FONT_IMPACT)
    font_stage_num = get_font(FONT_AGENCY_BOLD, 36, FONT_IMPACT)
    font_name = get_font(FONT_AGENCY_BOLD, 52, FONT_IMPACT)
    font_name_sub = get_font(FONT_AGENCY_BOLD, 22, FONT_IMPACT)
    font_badge = get_font(FONT_AGENCY_BOLD, 22, FONT_IMPACT)
    font_fx_logo = get_font(FONT_AGENCY_BOLD, 38, FONT_IMPACT)

    # 3c. Top-Left Supreme Rating ('105'), 'EPIC // III', and 'PUBG // SUPREME OP' Crest Badge
    draw_crimson_text(
        hud_img, (38, 32), str(rating), font_rating,
        core_color=(255, 255, 255, 255), rim_color=(254, 240, 138, 255),
        mid_color=(255, 30, 86, 250), outer_color=(190, 18, 60, 235),
        shadow_offset=(3, 4), outer_r=15, mid_r=6, rim_r=2, stroke_w=1
    )
    draw_crimson_text(
        hud_img, (42, 128), "EPIC //", font_stage_lbl,
        core_color=(255, 228, 230, 255), rim_color=(253, 164, 175, 250),
        mid_color=(255, 30, 86, 225), outer_color=(136, 19, 55, 195),
        shadow_offset=(2, 2), outer_r=10, mid_r=4, rim_r=1
    )
    draw_crimson_text(
        hud_img, (108, 120), "III", font_stage_num,
        core_color=(254, 240, 138, 255), rim_color=(253, 224, 71, 255),
        mid_color=(255, 30, 86, 240), outer_color=(190, 18, 60, 210),
        shadow_offset=(2, 2), outer_r=11, mid_r=5, rim_r=2
    )

    badge_x, badge_y, badge_w, badge_h = 42, 168, 124, 54
    badge_pts = [
        (badge_x, badge_y + 8), (badge_x + 8, badge_y),
        (badge_x + badge_w - 8, badge_y), (badge_x + badge_w, badge_y + 8),
        (badge_x + badge_w, badge_y + badge_h - 8), (badge_x + badge_w - 8, badge_y + badge_h),
        (badge_x + 8, badge_y + badge_h), (badge_x, badge_y + badge_h - 8)
    ]
    hud_draw = ImageDraw.Draw(hud_img)
    hud_draw.polygon(badge_pts, fill=(24, 3, 10, 242))
    draw_glowing_polyline(
        hud_img, badge_pts,
        core_color=(254, 240, 138, 255), mid_color=(255, 30, 86, 235), outer_color=(190, 18, 60, 195),
        core_width=2, mid_width=5, outer_width=10, mid_blur=3, outer_blur=7, closed=True
    )
    draw_crimson_text(
        hud_img, (badge_x + 12, badge_y + 5), "PUBG", get_font(FONT_AGENCY_BOLD, 20),
        core_color=(255, 255, 255, 255), rim_color=(253, 164, 175, 245),
        mid_color=(255, 30, 86, 215), outer_color=(136, 19, 55, 180),
        shadow_offset=(1, 2), outer_r=7, mid_r=3, rim_r=1
    )
    draw_crimson_text(
        hud_img, (badge_x + 12, badge_y + 27), "SUPREME OP", get_font(FONT_AGENCY_BOLD, 17),
        core_color=(254, 240, 138, 255), rim_color=(253, 164, 175, 250),
        mid_color=(255, 30, 86, 230), outer_color=(136, 19, 55, 190),
        shadow_offset=(1, 2), outer_r=8, mid_r=3, rim_r=1
    )

    # 3d. Bottom Angled Imperial Nameplate
    banner_y1 = int(HEIGHT * 0.815)
    banner_y2 = int(HEIGHT * 0.895)
    banner_pts = [(32, banner_y1 + 18), (WIDTH - 32, banner_y1), (WIDTH - 32, banner_y2), (32, banner_y2 + 18)]
    hud_draw = ImageDraw.Draw(hud_img)
    hud_draw.polygon(banner_pts, fill=(22, 3, 9, 244))
    hud_draw.polygon([(180, banner_y1 + 14), (265, banner_y1 + 12), (225, banner_y2 + 13), (140, banner_y2 + 15)], fill=(225, 29, 72, 34))

    # Triple glowing crimson-ruby-gold laser borders
    draw_glowing_polyline(
        hud_img, [(32, banner_y1 + 18), (WIDTH - 32, banner_y1)],
        core_color=(255, 241, 242, 255), mid_color=(255, 30, 86, 250), outer_color=(190, 18, 60, 220),
        core_width=3, mid_width=8, outer_width=16, mid_blur=4, outer_blur=10
    )
    draw_glowing_polyline(
        hud_img, [(32, banner_y1 + 23), (WIDTH - 32, banner_y1 + 5)],
        core_color=(254, 240, 138, 215), mid_color=(225, 29, 72, 165), outer_color=(136, 19, 55, 115),
        core_width=1, mid_width=3, outer_width=6, mid_blur=2, outer_blur=5
    )
    draw_glowing_polyline(
        hud_img, [(32, banner_y2 + 18), (WIDTH - 32, banner_y2)],
        core_color=(254, 240, 138, 250), mid_color=(255, 30, 86, 235), outer_color=(190, 18, 60, 200),
        core_width=2, mid_width=6, outer_width=14, mid_blur=3, outer_blur=8
    )

    name_x, name_y = 52, banner_y1 + 13
    draw_crimson_text(
        hud_img, (name_x, name_y), name.upper(), font_name,
        core_color=(255, 255, 255, 255), rim_color=(255, 228, 230, 255),
        mid_color=(255, 30, 86, 250), outer_color=(190, 18, 60, 230),
        shadow_offset=(2, 3), outer_r=14, mid_r=6, rim_r=2
    )
    draw_crimson_text(
        hud_img, (name_x, name_y + 55), sub.upper(), font_name_sub,
        core_color=(254, 240, 138, 255), rim_color=(253, 164, 175, 250),
        mid_color=(225, 29, 72, 235), outer_color=(136, 19, 55, 200),
        shadow_offset=(2, 2), outer_r=10, mid_r=4, rim_r=1
    )

    # 'EPIK' Rarity Pill Badge
    pill_w, pill_h = 132, 34
    pill_x, pill_y = WIDTH - 32 - pill_w - 20, banner_y1 + 15
    pill_pts = [(pill_x + 8, pill_y), (pill_x + pill_w, pill_y), (pill_x + pill_w - 8, pill_y + pill_h), (pill_x, pill_y + pill_h)]
    hud_draw = ImageDraw.Draw(hud_img)
    hud_draw.polygon(pill_pts, fill=(136, 19, 55, 215))
    hud_draw.polygon([(pill_x + 8, pill_y + 1), (pill_x + pill_w - 2, pill_y + 1), (pill_x + pill_w - 5, pill_y + pill_h // 2), (pill_x + 4, pill_y + pill_h // 2)], fill=(255, 30, 86, 85))
    draw_glowing_polyline(
        hud_img, pill_pts,
        core_color=(254, 240, 138, 255), mid_color=(255, 30, 86, 245), outer_color=(190, 18, 60, 210),
        core_width=2, mid_width=5, outer_width=11, mid_blur=3, outer_blur=8, closed=True
    )
    ebbox = hud_draw.textbbox((0, 0), "EPIK", font=font_badge)
    etx = pill_x + (pill_w - (ebbox[2] - ebbox[0])) // 2
    ety = pill_y + (pill_h - (ebbox[3] - ebbox[1])) // 2 - 2
    draw_crimson_text(
        hud_img, (etx, ety), "EPIK", font_badge,
        core_color=(255, 255, 255, 255), rim_color=(254, 240, 138, 255),
        mid_color=(255, 30, 86, 250), outer_color=(190, 18, 60, 225),
        shadow_offset=(1, 2), outer_r=10, mid_r=4, rim_r=1
    )

    # 3e. Upgraded 7-Star Supreme Rating Bar (★★★★★★★)
    draw_epic_7_stars(hud_img, 54, banner_y2 + 28, num_stars=7, star_spacing=27)

    # 3f. Upgraded Circular 'FX' Supreme Medallion (Bottom Right)
    fx_cx, fx_cy, fx_r = WIDTH - 80, HEIGHT - 76, 39
    med_bloom = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    mb_draw = ImageDraw.Draw(med_bloom)
    mb_draw.ellipse([fx_cx - fx_r - 4, fx_cy - fx_r - 4, fx_cx + fx_r + 4, fx_cy + fx_r + 4], outline=(190, 18, 60, 245), width=10)
    mb_draw.ellipse([fx_cx - fx_r, fx_cy - fx_r, fx_cx + fx_r, fx_cy + fx_r], outline=(255, 30, 86, 255), width=5)
    hud_img.alpha_composite(med_bloom.filter(ImageFilter.GaussianBlur(radius=9)))
    hud_img.alpha_composite(med_bloom.filter(ImageFilter.GaussianBlur(radius=3)))

    hud_draw = ImageDraw.Draw(hud_img)
    hud_draw.ellipse([fx_cx - fx_r, fx_cy - fx_r, fx_cx + fx_r, fx_cy + fx_r], fill=(22, 3, 9, 250), outline=(254, 240, 138, 255), width=3)
    hud_draw.ellipse([fx_cx - fx_r + 5, fx_cy - fx_r + 5, fx_cx + fx_r - 5, fx_cy + fx_r - 5], outline=(255, 30, 86, 230), width=1)
    hud_draw.ellipse([fx_cx - fx_r + 8, fx_cy - fx_r + 8, fx_cx + fx_r - 8, fx_cy + fx_r - 8], outline=(253, 224, 71, 205), width=1)

    fx_bbox = hud_draw.textbbox((0, 0), "FX", font=font_fx_logo)
    draw_crimson_text(
        hud_img, (fx_cx - (fx_bbox[2] - fx_bbox[0]) // 2, fx_cy - (fx_bbox[3] - fx_bbox[1]) // 2 - 2), "FX", font_fx_logo,
        core_color=(255, 255, 255, 255), rim_color=(254, 240, 138, 255),
        mid_color=(255, 30, 86, 250), outer_color=(190, 18, 60, 225),
        shadow_offset=(2, 2), outer_r=11, mid_r=5, rim_r=2
    )

    # 3g. Upgraded 4-Layer Imperial Crimson-Gold Plasma Frame + Apex Crown Crest
    draw_epic_imperial_frame(hud_img)

    final_card = Image.alpha_composite(card_bg, hud_img)
    if output_png_path:
        os.makedirs(os.path.dirname(output_png_path), exist_ok=True)
        final_card.save(output_png_path, "PNG", quality=98)
        print(f"-> Successfully saved Epic card: {output_png_path}")
    return final_card


def get_epic_cards_meta(cutouts_dir="c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts"):
    return [
        {
            'id': 23,
            'name': 'BLOOD RAVEN',
            'rating': 105,
            'sub': 'BLOOD RAVEN X-SUIT // CRIMSON STORM',
            'code': 'FX-23',
            'cutout': os.path.join(cutouts_dir, 'cutout_23.png')
        },
        {
            'id': 24,
            'name': 'EMERALD EMPRESS',
            'rating': 105,
            'sub': 'SOVEREIGN QUEEN // EMERALD SILK',
            'code': 'FX-24',
            'cutout': os.path.join(cutouts_dir, 'cutout_24.png')
        },
        {
            'id': 25,
            'name': 'GOLDEN PHARAOH',
            'rating': 105,
            'sub': 'IMMORTAL GOD-KING // ANUBIS THRONE',
            'code': 'FX-25',
            'cutout': os.path.join(cutouts_dir, 'cutout_25.png')
        }
    ]


def main():
    base_brain = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8"
    cutouts_dir = "c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts"
    dest_frontend = "c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/frontend/public/images/cards"

    cards_meta = get_epic_cards_meta(cutouts_dir)
    if len(sys.argv) > 1:
        target_ids = [int(a) for a in sys.argv[1:] if a.isdigit()]
        if target_ids:
            cards_meta = [c for c in cards_meta if c['id'] in target_ids]

    for c in cards_meta:
        out_dest = os.path.join(dest_frontend, f"card_{str(c['id']).zfill(2)}.png")
        out_brain = os.path.join(base_brain, f"card_{str(c['id']).zfill(2)}.png")
        res_card = composite_epic_card(c, c['cutout'], out_dest)
        if os.path.exists(base_brain):
            res_card.save(out_brain, "PNG")
            print(f"-> Also copied to brain artifact: {out_brain}")


if __name__ == "__main__":
    main()
