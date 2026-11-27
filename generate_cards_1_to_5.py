import os
import math
import random
import shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance, ImageChops, ImageFont

W, H = 720, 1020

SRC_DIR = r"C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded"
OUT_DIR = r"c:\Users\Smart Pc\Downloads\Loyihalar\Fx TDM matchbot\frontend\public\images\cards"
PREVIEW_DIR = r"C:\Users\Smart Pc\.gemini\antigravity\brain\58dcc602-5f91-4836-952d-3dd9186027d8"

os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(PREVIEW_DIR, exist_ok=True)

def get_font(size, bold=True):
    candidates = [
        r"C:\Windows\Fonts\bahnschrift.ttf",
        r"C:\Windows\Fonts\impact.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\consolab.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()

def screen_blend(base_rgba, glow_rgba):
    """Additive / Screen blend of a glow RGBA image onto base RGBA image."""
    b = np.array(base_rgba, dtype=np.float32)
    g = np.array(glow_rgba, dtype=np.float32)
    alpha = (g[:, :, 3:4] / 255.0)
    g_rgb = g[:, :, :3] * alpha
    b_rgb = b[:, :, :3]
    screened = 255.0 - ((255.0 - b_rgb) * (255.0 - g_rgb) / 255.0)
    dodged = np.clip(b_rgb + g_rgb * 0.85, 0, 255)
    out_rgb = np.clip(screened * 0.55 + dodged * 0.45, 0, 255)
    b[:, :, :3] = out_rgb
    b[:, :, 3] = 255
    return Image.fromarray(b.astype(np.uint8), "RGBA")

def create_cyber_arena_bg(accent_rgb=(74, 222, 128), secondary_rgb=(16, 185, 129),
                          center_xy=(360, 380), hex_opacity=42, seed=42):
    """Creates a rich 720x1020 PUBG Tactical Cyber-Arena background."""
    rng = random.Random(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = center_xy

    dist = np.sqrt(((xx - cx) / (W * 0.65)) ** 2 + ((yy - cy) / (H * 0.55)) ** 2)
    core = np.clip(1.0 - dist, 0.0, 1.0) ** 1.6
    mid_glow = np.clip(1.0 - dist * 0.65, 0.0, 1.0) ** 2.2

    bg = np.zeros((H, W, 4), dtype=np.float32)
    bg[:, :, 0] = 3 + mid_glow * 10 + core * (accent_rgb[0] * 0.28 + secondary_rgb[0] * 0.18)
    bg[:, :, 1] = 8 + mid_glow * 34 + core * (accent_rgb[1] * 0.36 + secondary_rgb[1] * 0.16)
    bg[:, :, 2] = 15 + mid_glow * 24 + core * (accent_rgb[2] * 0.32 + secondary_rgb[2] * 0.20)
    bg[:, :, 3] = 255.0

    wave = np.sin((xx * 0.025 + yy * 0.018)) * 0.5 + 0.5
    scan = ((yy.astype(int) % 4) == 0).astype(np.float32)
    bg[:, :, 1] += wave * 8.0 * mid_glow + scan * 3.5
    bg[:, :, 2] += wave * 5.0 * mid_glow

    img = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8), "RGBA")
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # 1. Perspective Cyber Grid at bottom & top
    horizon_y = int(cy + 80)
    for i in range(-12, 13):
        x_end = cx + i * 95
        draw.line([(cx + i * 14, horizon_y), (x_end, H)], fill=(*accent_rgb, 26), width=1)
        draw.line([(cx + i * 14, horizon_y - 160), (x_end, 0)], fill=(*secondary_rgb, 18), width=1)
    for step in range(1, 14):
        yk = horizon_y + int((step / 13.0) ** 1.8 * (H - horizon_y))
        draw.line([(0, yk), (W, yk)], fill=(*accent_rgb, int(14 + step * 1.5)), width=1)

    # 2. Hexagonal Tech Honeycomb Mesh
    hex_r = 28
    dx = hex_r * 1.5
    dy = hex_r * math.sqrt(3)
    for row in range(int(H / dy) + 2):
        for col in range(int(W / dx) + 2):
            hx = col * dx
            hy = row * dy + (col % 2) * (dy / 2)
            d_center = math.hypot(hx - cx, hy - cy)
            if 110 < d_center < 460 and (row + col * 3) % 3 == 0:
                alpha_h = int(max(0, min(hex_opacity, (1.0 - d_center / 480.0) * hex_opacity)))
                if alpha_h > 4:
                    pts = [
                        (hx + hex_r * 0.88 * math.cos(math.radians(60 * k)),
                         hy + hex_r * 0.88 * math.sin(math.radians(60 * k)))
                        for k in range(6)
                    ]
                    col_h = accent_rgb if (row + col) % 2 == 0 else secondary_rgb
                    draw.polygon(pts, outline=(*col_h, alpha_h))
                    if rng.random() < 0.14:
                        draw.polygon(pts, fill=(*col_h, alpha_h // 3))

    # 3. Diagonal Neon Laser Beams
    beam_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bdraw = ImageDraw.Draw(beam_layer)
    beams = [
        ((-80, cy - 220), (W + 80, cy + 160), accent_rgb, 6),
        ((-80, cy + 240), (W + 80, cy - 180), secondary_rgb, 5),
        ((cx - 260, -40), (cx + 280, H + 40), accent_rgb, 3),
        ((cx + 240, -40), (cx - 240, H + 40), secondary_rgb, 3),
    ]
    for p1, p2, col, w_line in beams:
        bdraw.line([p1, p2], fill=(*col, 95), width=w_line * 3)
        bdraw.line([p1, p2], fill=(255, 255, 255, 130), width=max(1, w_line // 2))
    beam_blur = beam_layer.filter(ImageFilter.GaussianBlur(10))
    img = screen_blend(img, beam_blur)
    img = Image.alpha_composite(img, overlay)
    img = screen_blend(img, beam_layer)

    # 4. Concentric Tactical Radar Circles behind character
    radar = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rdraw = ImageDraw.Draw(radar)
    for r_rad, a_rad, w_rad in [(155, 120, 2), (215, 95, 2), (275, 70, 1), (335, 45, 1)]:
        bbox = [cx - r_rad, cy - r_rad, cx + r_rad, cy + r_rad]
        rdraw.ellipse(bbox, outline=(*accent_rgb, a_rad), width=w_rad)
    for start_a in range(0, 360, 45):
        bbox = [cx - 245, cy - 245, cx + 245, cy + 245]
        rdraw.arc(bbox, start=start_a, end=start_a + 22, fill=(*secondary_rgb, 165), width=4)
        bbox2 = [cx - 185, cy - 185, cx + 185, cy + 185]
        rdraw.arc(bbox2, start=start_a + 15, end=start_a + 35, fill=(220, 255, 235, 140), width=2)
    for deg in range(0, 360, 6):
        rad = math.radians(deg)
        r_in = 272 if deg % 30 != 0 else 264
        r_out = 280 if deg % 30 != 0 else 288
        x1, y1 = cx + r_in * math.cos(rad), cy + r_in * math.sin(rad)
        x2, y2 = cx + r_out * math.cos(rad), cy + r_out * math.sin(rad)
        col_t = secondary_rgb if deg % 30 == 0 else accent_rgb
        rdraw.line([(x1, y1), (x2, y2)], fill=(*col_t, 130 if deg % 30 == 0 else 70), width=2 if deg % 30 == 0 else 1)

    radar_glow = radar.filter(ImageFilter.GaussianBlur(6))
    img = screen_blend(img, radar_glow)
    img = Image.alpha_composite(img, radar)
    return img

def enhance_subject_hdr(pil_rgb, contrast=1.18, sharpness=1.45, color=1.12, brightness=1.03):
    im = ImageEnhance.Brightness(pil_rgb).enhance(brightness)
    im = ImageEnhance.Contrast(im).enhance(contrast)
    im = ImageEnhance.Color(im).enhance(color)
    im = im.filter(ImageFilter.UnsharpMask(radius=2.2, percent=int((sharpness - 1.0) * 180), threshold=2))
    return im

def make_rim_glow_from_mask(mask_l, primary_rgb=(74, 222, 128), secondary_rgb=(255, 255, 255), intensity=1.0):
    """Creates a clean outer + edge neon rim light around a subject alpha mask."""
    dilated = mask_l.filter(ImageFilter.MaxFilter(9))
    eroded = mask_l.filter(ImageFilter.MinFilter(5))
    edge = ImageChops.subtract(dilated, eroded)
    edge_wide = edge.filter(ImageFilter.GaussianBlur(11))
    edge_tight = edge.filter(ImageFilter.GaussianBlur(2.5))

    w_arr = (np.array(edge_wide, dtype=np.float32) / 255.0) * intensity
    t_arr = (np.array(edge_tight, dtype=np.float32) / 255.0) * intensity

    out = np.zeros((H, W, 4), dtype=np.float32)
    out[:, :, 0] = np.clip(w_arr * primary_rgb[0] * 1.25 + t_arr * secondary_rgb[0] * 0.90, 0, 255)
    out[:, :, 1] = np.clip(w_arr * primary_rgb[1] * 1.25 + t_arr * secondary_rgb[1] * 0.90, 0, 255)
    out[:, :, 2] = np.clip(w_arr * primary_rgb[2] * 1.25 + t_arr * secondary_rgb[2] * 0.90, 0, 255)
    out[:, :, 3] = np.clip((w_arr * 0.80 + t_arr * 0.90) * 255.0, 0, 255)
    return Image.fromarray(out.astype(np.uint8), "RGBA")

def draw_lightning_bolt(draw, p1, p2, color_outer, color_core=(255, 255, 255, 240),
                        displace=20, detail=4, width_outer=4, width_core=2, rng=None):
    if rng is None:
        rng = random.Random()
    pts = [p1, p2]
    for _ in range(detail):
        new_pts = [pts[0]]
        for i in range(len(pts) - 1):
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            mx = (x1 + x2) * 0.5 + (rng.random() - 0.5) * displace
            my = (y1 + y2) * 0.5 + (rng.random() - 0.5) * displace
            new_pts.extend([(mx, my), pts[i + 1]])
        pts = new_pts
        displace *= 0.52
    draw.line(pts, fill=color_outer, width=width_outer, joint="curve")
    draw.line(pts, fill=color_core, width=width_core, joint="curve")

def draw_glowing_orb(draw, x, y, r, color_rgb, alpha=220):
    for mult, a_scale in [(2.4, 0.16), (1.6, 0.36), (1.0, 0.75), (0.42, 1.0)]:
        rr = r * mult
        col = (255, 255, 255) if mult < 0.6 else color_rgb
        a = int(min(255, alpha * a_scale))
        draw.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(*col, a))

def apply_foreground_hud_and_vignette(card_img, card_code, codename, spec_tag,
                                      accent_rgb=(74, 222, 128), secondary_rgb=(56, 189, 248), seed=10):
    rng = random.Random(seed)
    base = card_img.copy()

    # 1. Bottom 24% Smooth Dark Vignette + Top & Side Edge Vignette
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    bottom_fade = np.clip((yy - H * 0.70) / (H * 0.28), 0.0, 1.0) ** 1.45
    top_fade = np.clip((H * 0.09 - yy) / (H * 0.09), 0.0, 1.0) ** 1.5 * 0.55
    side_fade = np.clip((np.abs(xx - W * 0.5) - W * 0.40) / (W * 0.10), 0.0, 1.0) ** 1.6 * 0.45
    dark_mask = np.clip(bottom_fade * 0.92 + top_fade + side_fade * (1.0 - bottom_fade * 0.5), 0.0, 0.95)

    arr = np.array(base, dtype=np.float32)
    arr[:, :, 0] = arr[:, :, 0] * (1.0 - dark_mask) + 2.0 * dark_mask
    arr[:, :, 1] = arr[:, :, 1] * (1.0 - dark_mask) + 10.0 * dark_mask
    arr[:, :, 2] = arr[:, :, 2] * (1.0 - dark_mask) + 7.0 * dark_mask
    base = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")

    # 2. Foreground Bokeh & Floating Sparks
    fx_glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fdraw = ImageDraw.Draw(fx_glow)
    for _ in range(38):
        px = rng.randint(24, W - 24)
        py = rng.randint(40, int(H * 0.80))
        if 235 < px < 485 and 140 < py < 440:
            continue
        col = accent_rgb if rng.random() < 0.62 else secondary_rgb
        rad = rng.uniform(1.8, 5.2)
        draw_glowing_orb(fdraw, px, py, rad, col, alpha=rng.randint(130, 230))
        if rng.random() < 0.45:
            dx_t = rng.uniform(-14, 14)
            dy_t = rng.uniform(-22, -6)
            fdraw.line([(px, py), (px + dx_t, py + dy_t)], fill=(*col, 130), width=1)

    base = screen_blend(base, fx_glow.filter(ImageFilter.GaussianBlur(1.2)))

    # 3. Crisp Tactical HUD Overlay
    hud = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    hdraw = ImageDraw.Draw(hud)
    f_tiny = get_font(11, bold=True)
    f_small = get_font(13, bold=True)

    m_x, m_top, m_bot = 22, 22, int(H * 0.74)
    b_len = 36
    hdraw.line([(m_x, m_top + b_len), (m_x, m_top + 8), (m_x + 8, m_top), (m_x + b_len, m_top)],
               fill=(*accent_rgb, 210), width=2)
    hdraw.line([(W - m_x - b_len, m_top), (W - m_x - 8, m_top), (W - m_x, m_top + 8), (W - m_x, m_top + b_len)],
               fill=(*accent_rgb, 210), width=2)
    hdraw.line([(m_x, m_bot - b_len), (m_x, m_bot - 8), (m_x + 8, m_bot), (m_x + b_len, m_bot)],
               fill=(*secondary_rgb, 180), width=2)
    hdraw.line([(W - m_x - b_len, m_bot), (W - m_x - 8, m_bot), (W - m_x, m_bot - 8), (W - m_x, m_bot - b_len)],
               fill=(*secondary_rgb, 180), width=2)

    for y_tick in range(130, m_bot - 50, 18):
        w_t = 10 if (y_tick // 18) % 4 == 0 else 5
        col_t = (*accent_rgb, 150) if (y_tick // 18) % 4 == 0 else (*accent_rgb, 75)
        hdraw.line([(m_x, y_tick), (m_x + w_t, y_tick)], fill=col_t, width=1)
        hdraw.line([(W - m_x - w_t, y_tick), (W - m_x, y_tick)], fill=col_t, width=1)

    hdraw.line([(210, 26), (510, 26)], fill=(*accent_rgb, 110), width=1)
    hdraw.polygon([(330, 26), (390, 26), (382, 33), (338, 33)], fill=(*accent_rgb, 150))
    hdraw.text((238, 11), f"SYS // {card_code} // {codename}", fill=(215, 255, 235, 195), font=f_tiny)

    bx = W - 34
    by = 160
    for k in range(18):
        bh = 2 if k % 3 == 0 else 4
        hdraw.rectangle([bx - (8 if k % 2 == 0 else 5), by, bx, by + bh], fill=(*secondary_rgb, 145))
        by += bh + 3
    hdraw.text((28, m_bot - 22), f"TDM-CORE // {spec_tag}", fill=(*accent_rgb, 185), font=f_small)

    base = Image.alpha_composite(base, hud)
    return base.convert("RGB")


# ==============================================================================
# CARD 1: FX-01 — RAVEN FEATHER VALKYRIE (Peace Gesture + Bird Skull + Feathers)
# ==============================================================================
def build_card_01():
    src_path = os.path.join(SRC_DIR, "media_1792173406411_cb1e5a8e.png")
    raw = Image.open(src_path).convert("RGB")
    scaled_w, scaled_h = 648, 1152
    im_scaled = raw.resize((scaled_w, scaled_h), Image.Resampling.LANCZOS)
    canvas_rgb = Image.new("RGB", (W, H), (140, 115, 90))
    off_x, off_y = (W - scaled_w) // 2 + 12, -38
    canvas_rgb.paste(im_scaled, (off_x, off_y))

    arr = np.array(canvas_rgb, dtype=np.float32)
    R, G, B = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    L = 0.299 * R + 0.587 * G + 0.114 * B
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    # Exact Halo-Free & Blob-Free Subject Segmentation for Card 1:
    # 1) Solid interior core polygon covering her face, chin, neck, glove palm, torso, and skull pauldron:
    core_poly = Image.new("L", (W, H), 0)
    ImageDraw.Draw(core_poly).polygon([
        (335, 225), (495, 225), (535, 340), (505, 480), # Head, face, chin, neck
        (595, 515), (655, 690), (665, 1020), (95, 1020), # Right shoulder & torso
        (65, 845), (58, 705), (90, 625),                 # Left bird-skull pauldron & feathers
        (172, 480), (195, 395), (265, 395), (292, 475),  # Forearm & white glove palm
        (335, 455), (325, 345),
    ], fill=255)
    core_arr = np.array(core_poly, dtype=np.float32) / 255.0

    # 2) Outer boundary polygon (excludes all upper-left & upper-right desert background!)
    outer_poly = Image.new("L", (W, H), 0)
    ImageDraw.Draw(outer_poly).polygon([
        (295, 175), (545, 175), (575, 345), (555, 465),
        (680, 520), (695, 1020), (42, 1020), (35, 650),
        (145, 470), (155, 330), (258, 325), (295, 425),
    ], fill=255)
    outer_arr = np.array(outer_poly, dtype=np.float32) / 255.0

    # Inside outer_arr, refine hair strands (L < 98), peace fingers ((G - B) <= 10.5), and red/black feathers:
    red_feather = (R - G) > 38
    edge_detail = ((L < 98) | ((G - B) <= 10.5) | red_feather).astype(np.float32) * outer_arr
    fg = np.clip(np.maximum(core_arr, edge_detail), 0.0, 1.0)
    fg = np.where((xx < off_x + 4) | (xx > off_x + scaled_w - 4), 0.0, fg)
    fg = np.where((xx < 115) & (yy > 865) & ((G - B) > 12), 0.0, fg)

    subj_alpha = Image.fromarray((fg * 255.0).astype(np.uint8), "L")
    subj_alpha = subj_alpha.filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.GaussianBlur(2.8))

    bg_arena = create_cyber_arena_bg(
        accent_rgb=(74, 222, 128),
        secondary_rgb=(255, 30, 86),
        center_xy=(412, 355),
        hex_opacity=44,
        seed=101,
    )

    # Holographic Cyber-Raven Wings behind her shoulders
    wings = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    wdraw = ImageDraw.Draw(wings)
    for side in (-1, 1):
        anchor_x = 410 + side * 85
        anchor_y = 485
        for k in range(11):
            ang = math.radians((-28 + k * 9) if side == 1 else (208 - k * 9))
            length = 265 - k * 14
            tip_x = anchor_x + math.cos(ang) * length
            tip_y = anchor_y + math.sin(ang) * length
            mid_x = anchor_x + math.cos(ang - side * 0.12) * (length * 0.6)
            mid_y = anchor_y + math.sin(ang - side * 0.12) * (length * 0.6)
            col_w = (74, 222, 128, 150 - k * 8) if k % 2 == 0 else (255, 30, 86, 160 - k * 8)
            wdraw.polygon([
                (anchor_x, anchor_y + k * 8),
                (mid_x, mid_y - 12),
                (tip_x, tip_y),
                (mid_x, mid_y + 12),
            ], fill=(*col_w[:3], col_w[3] // 3), outline=col_w)
    bg_arena = screen_blend(bg_arena, wings.filter(ImageFilter.GaussianBlur(4)))
    bg_arena = Image.alpha_composite(bg_arena, wings)

    subj_hdr = enhance_subject_hdr(canvas_rgb, contrast=1.22, sharpness=1.55, color=1.18, brightness=1.02)
    s_arr = np.array(subj_hdr, dtype=np.float32)
    feather_mask = np.clip((s_arr[:, :, 0] - s_arr[:, :, 1] - 35.0) / 60.0, 0.0, 1.0)
    s_arr[:, :, 0] = np.clip(s_arr[:, :, 0] + feather_mask * 55.0, 0, 255)
    s_arr[:, :, 2] = np.clip(s_arr[:, :, 2] + feather_mask * 25.0, 0, 255)
    subj_hdr = Image.fromarray(s_arr.astype(np.uint8), "RGB")

    rim = make_rim_glow_from_mask(subj_alpha, primary_rgb=(74, 222, 128), secondary_rgb=(255, 45, 95), intensity=0.95)
    comp = screen_blend(bg_arena, rim)

    subj_rgba = subj_hdr.copy()
    subj_rgba.putalpha(subj_alpha)
    comp = Image.alpha_composite(comp, subj_rgba)
    comp = screen_blend(comp, rim.filter(ImageFilter.GaussianBlur(2)))

    vfx = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vdraw = ImageDraw.Draw(vfx)

    # Exact pupil coordinates on scaled canvas:
    left_eye = (int(305 * 1.125 + off_x), int(355 * 1.125 + off_y))
    right_eye = (int(387 * 1.125 + off_x), int(363 * 1.125 + off_y))
    for ex, ey in [left_eye, right_eye]:
        draw_glowing_orb(vdraw, ex, ey, 4.8, (56, 248, 195), alpha=175)

    # Peace Gesture Target-Lock HUD around fingertips
    f1 = (int(174 * 1.125 + off_x), int(355 * 1.125 + off_y))
    f2 = (int(214 * 1.125 + off_x), int(342 * 1.125 + off_y))
    p_cx, p_cy = (int(196 * 1.125 + off_x), int(395 * 1.125 + off_y))

    draw_glowing_orb(vdraw, f1[0], f1[1], 8.5, (74, 222, 128), alpha=230)
    draw_glowing_orb(vdraw, f2[0], f2[1], 8.5, (255, 40, 95), alpha=230)
    vdraw.line([f1, (p_cx, p_cy), f2], fill=(74, 222, 128, 210), width=2)

    for r_lock, col_l in [(66, (74, 222, 128, 215)), (82, (255, 40, 95, 175))]:
        vdraw.arc([p_cx - r_lock, p_cy - r_lock, p_cx + r_lock, p_cy + r_lock],
                  start=200, end=340, fill=col_l, width=3)
        vdraw.arc([p_cx - r_lock, p_cy - r_lock, p_cx + r_lock, p_cy + r_lock],
                  start=20, end=160, fill=col_l, width=2)
    vdraw.line([(p_cx - 94, p_cy), (p_cx - 70, p_cy)], fill=(74, 222, 128, 230), width=2)
    vdraw.line([(p_cx + 70, p_cy), (p_cx + 94, p_cy)], fill=(74, 222, 128, 230), width=2)
    vdraw.line([(p_cx, p_cy - 94), (p_cx, p_cy - 70)], fill=(74, 222, 128, 230), width=2)
    vdraw.text((p_cx - 72, p_cy - 112), "V-LOCK // PEACEMAKER", fill=(180, 255, 215, 235), font=get_font(12))

    # Bird-Skull Pauldron Energy Aura
    sk_x, sk_y = int(78 * 1.125 + off_x), int(735 * 1.125 + off_y)
    draw_glowing_orb(vdraw, sk_x, sk_y, 24, (255, 30, 86), alpha=155)
    rng1 = random.Random(11)
    for _ in range(3):
        draw_lightning_bolt(vdraw, (sk_x - 18, sk_y + 32), (sk_x + 32, sk_y - 42),
                            color_outer=(255, 30, 86, 220), displace=16, width_outer=4, rng=rng1)

    # Floating Cyber-Raven Energy Feathers
    feather_specs = [
        (135, 250, -35, 1.0, (255, 30, 86)),
        (595, 280, 40, 1.1, (74, 222, 128)),
        (165, 595, -55, 0.9, (74, 222, 128)),
        (610, 560, 28, 1.15, (255, 30, 86)),
        (540, 190, 18, 0.85, (255, 30, 86)),
        (295, 680, -22, 0.95, (74, 222, 128)),
    ]
    for fx, fy, deg_f, sc, fcol in feather_specs:
        rad = math.radians(deg_f)
        cos_a, sin_a = math.cos(rad), math.sin(rad)
        L_f, W_f = 42 * sc, 13 * sc
        local_pts = [(-L_f, 0), (-L_f * 0.3, -W_f), (L_f * 0.4, -W_f * 0.6), (L_f, 0),
                     (L_f * 0.4, W_f * 0.6), (-L_f * 0.3, W_f)]
        rot_pts = [(fx + x * cos_a - y * sin_a, fy + x * sin_a + y * cos_a) for x, y in local_pts]
        vdraw.polygon(rot_pts, fill=(*fcol, 85), outline=(*fcol, 235))
        vdraw.line([(fx - L_f * cos_a, fy - L_f * sin_a), (fx + L_f * cos_a, fy + L_f * sin_a)],
                   fill=(255, 255, 255, 220), width=2)

    comp = screen_blend(comp, vfx.filter(ImageFilter.GaussianBlur(5)))
    comp = Image.alpha_composite(comp, vfx)

    return apply_foreground_hud_and_vignette(
        comp, "FX-01", "RAVEN VALKYRIE", "FEATHER-STRIKE // V-LOCK",
        accent_rgb=(74, 222, 128), secondary_rgb=(255, 30, 86), seed=101
    )


# ==============================================================================
# CARD 2: FX-02 — GOLDEN HORNED LEVEL-3 SPIKED HELMET (Spikes Plasma + Halo)
# ==============================================================================
def build_card_02():
    src_path = os.path.join(SRC_DIR, "media_1792173418457_12ee0cab.png")
    raw = Image.open(src_path).convert("RGB")
    scaled_w, scaled_h = 660, 1155
    im_scaled = raw.resize((scaled_w, scaled_h), Image.Resampling.LANCZOS)
    canvas_rgb = Image.new("RGB", (W, H), (12, 11, 8))
    off_x, off_y = (W - scaled_w) // 2, -65
    canvas_rgb.paste(im_scaled, (off_x, off_y))

    arr = np.array(canvas_rgb, dtype=np.float32)
    R, G, B = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    L = 0.299 * R + 0.587 * G + 0.114 * B

    # Clean anatomical silhouette polygon of the operative + spiked helmet + chair
    # so there are ZERO internal holes on her tank top straps and ZERO wooden wall plank lines!
    sil_mask = Image.new("L", (W, H), 0)
    sdraw = ImageDraw.Draw(sil_mask)
    # Polygon enclosing her helmet, spikes, right arm, chair back, torso, left arm, and cargo pants
    sdraw.polygon([
        (225, 185), (262, 185), (345, 235), (378, 315), # Spikes & helmet top
        (465, 308), (668, 445), (662, 488), (475, 550), # Left arm raised to helmet
        (505, 725), (695, 865), (695, 1020), (310, 1020), # Cargo pants & legs
        (165, 920), (118, 610), (32, 585), (28, 535),   # Chair back & right arm
        (185, 470), (262, 455), (255, 405), (185, 360), # Neck & helmet back
        (182, 265),
    ], fill=255)
    sil_arr = np.array(sil_mask, dtype=np.float32) / 255.0

    # Refine outer boundary using luminance while keeping the interior core 100% solid!
    interior_core = Image.new("L", (W, H), 0)
    ImageDraw.Draw(interior_core).polygon([
        (240, 235), (345, 260), (362, 355), (445, 330), (615, 455), (445, 515),
        (485, 755), (650, 895), (640, 1020), (320, 1020), (185, 900), (145, 595),
        (65, 560), (205, 490), (275, 465), (210, 350)
    ], fill=255)
    core_arr = np.array(interior_core, dtype=np.float32) / 255.0

    fg_prob = np.clip(sil_arr * np.clip((L - 14.0) / 16.0, 0.0, 1.0) + core_arr, 0.0, 1.0)
    subj_alpha = Image.fromarray((fg_prob * 255.0).astype(np.uint8), "L")
    subj_alpha = subj_alpha.filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.GaussianBlur(3.2))

    h_cx, h_cy = 290, 275
    bg_arena = create_cyber_arena_bg(
        accent_rgb=(250, 204, 21),    # Solar Gold #FACC15
        secondary_rgb=(74, 222, 128), # PUBG Neon Emerald #4ADE80
        center_xy=(h_cx, h_cy),
        hex_opacity=46,
        seed=202,
    )

    # Volumetric Golden-Emerald God-Rays beaming from top-left
    rays = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rdraw = ImageDraw.Draw(rays)
    for k in range(7):
        x_top = 80 + k * 75
        rdraw.polygon([
            (x_top, 0),
            (x_top + 48, 0),
            (x_top + 280, H),
            (x_top + 165, H),
        ], fill=(250, 204, 21, 18 if k % 2 == 0 else 12))
    rays = rays.filter(ImageFilter.GaussianBlur(22))
    bg_arena = screen_blend(bg_arena, rays)

    subj_hdr = enhance_subject_hdr(canvas_rgb, contrast=1.26, sharpness=1.55, color=1.22, brightness=1.08)

    # Outer rim glow strictly around her clean silhouette mask!
    rim = make_rim_glow_from_mask(subj_alpha, primary_rgb=(250, 204, 21), secondary_rgb=(74, 222, 128), intensity=0.90)

    comp = screen_blend(bg_arena, rim)
    subj_rgba = subj_hdr.copy()
    subj_rgba.putalpha(subj_alpha)
    comp = Image.alpha_composite(comp, subj_rgba)
    comp = screen_blend(comp, rim.filter(ImageFilter.GaussianBlur(2)))

    vfx = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vdraw = ImageDraw.Draw(vfx)

    scale = scaled_w / 585.0
    spike1 = (int(173 * scale + off_x), int(244 * scale + off_y))
    spike2 = (int(201 * scale + off_x), int(224 * scale + off_y))

    for sx_p, sy_p in [spike1, spike2]:
        draw_glowing_orb(vdraw, sx_p, sy_p, 13, (250, 204, 21), alpha=245)
        vdraw.line([(sx_p - 30, sy_p), (sx_p + 30, sy_p)], fill=(255, 250, 200, 220), width=2)
        vdraw.line([(sx_p, sy_p - 34), (sx_p, sy_p + 20)], fill=(255, 250, 200, 220), width=2)

    rng2 = random.Random(202)
    draw_lightning_bolt(vdraw, spike1, (spike1[0] - 85, spike1[1] - 115),
                        color_outer=(250, 204, 21, 235), displace=22, width_outer=5, rng=rng2)
    draw_lightning_bolt(vdraw, spike2, (spike2[0] + 95, spike2[1] - 125),
                        color_outer=(74, 222, 128, 235), displace=22, width_outer=5, rng=rng2)
    draw_lightning_bolt(vdraw, spike1, spike2,
                        color_outer=(250, 204, 21, 245), displace=10, width_outer=4, rng=rng2)
    draw_lightning_bolt(vdraw, spike2, (spike2[0] + 155, spike2[1] - 45),
                        color_outer=(250, 204, 21, 210), displace=16, width_outer=3, rng=rng2)

    for r_h, col_h, w_h in [(128, (250, 204, 21, 215), 3), (148, (74, 222, 128, 185), 2)]:
        vdraw.arc([h_cx - r_h, h_cy - r_h, h_cx + r_h, h_cy + r_h],
                  start=195, end=345, fill=col_h, width=w_h)
    vdraw.text((h_cx - 95, h_cy - 172), "LVL.3 // GOLDEN HORN APEX", fill=(255, 240, 150, 235), font=get_font(13))

    glove_xy = (int(345 * scale + off_x), int(350 * scale + off_y))
    vdraw.arc([glove_xy[0] - 42, glove_xy[1] - 42, glove_xy[0] + 42, glove_xy[1] + 42],
              start=30, end=310, fill=(250, 204, 21, 185), width=2)
    draw_glowing_orb(vdraw, glove_xy[0] - 28, glove_xy[1] - 12, 6, (74, 222, 128), alpha=210)

    comp = screen_blend(comp, vfx.filter(ImageFilter.GaussianBlur(5)))
    comp = Image.alpha_composite(comp, vfx)

    return apply_foreground_hud_and_vignette(
        comp, "FX-02", "APEX VALKYRIE", "LVL-3 SPIKED HELMET // GOLD CORE",
        accent_rgb=(250, 204, 21), secondary_rgb=(74, 222, 128), seed=202
    )


# ==============================================================================
# CARD 3: FX-03 — CRIMSON BOOTH GOLDEN SHINOBI (Horns + Shh Gesture + Gold Suit)
# ==============================================================================
def build_card_03():
    src_path = os.path.join(SRC_DIR, "media_1792173432824_e20eced4.jpg")
    raw = Image.open(src_path).convert("RGB")
    canvas_rgb = raw.resize((W, H), Image.Resampling.LANCZOS)

    arr = np.array(canvas_rgb, dtype=np.float32)
    R, G, B = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    is_window_pane = ((xx > 500) & (yy < 580) & (B > 105) & (B >= R - 15)) | \
                     ((xx > 125) & (xx < 290) & (yy > 215) & (yy < 400) & (B > 95)) | \
                     ((xx > 30) & (xx < 155) & (yy > 640) & (yy < 875) & (B > 110)) | \
                     ((xx > 20) & (xx < 95) & (yy < 210) & (B > 110))
    win_mask = Image.fromarray((is_window_pane.astype(np.uint8) * 255), "L").filter(ImageFilter.GaussianBlur(3.0))

    cyber_window = create_cyber_arena_bg(
        accent_rgb=(74, 222, 128),
        secondary_rgb=(255, 30, 86),
        center_xy=(385, 220),
        hex_opacity=65,
        seed=303,
    ).convert("RGB")

    win_arr = np.array(win_mask, dtype=np.float32)[:, :, None] / 255.0 * 0.85
    cw_arr = np.array(cyber_window, dtype=np.float32)
    arr_mod = arr * (1.0 - win_arr) + cw_arr * win_arr

    R_m, G_m, B_m = arr_mod[:, :, 0], arr_mod[:, :, 1], arr_mod[:, :, 2]
    gold_score = np.clip(((R_m - B_m) + (G_m - B_m) - 45.0) / 85.0, 0.0, 1.0) * \
                 np.clip((G_m - 75.0) / 60.0, 0.0, 1.0)
    red_score = np.clip((R_m - G_m - 45.0) / 70.0, 0.0, 1.0) * (yy < 260)

    arr_mod[:, :, 0] = np.clip(arr_mod[:, :, 0] + gold_score * 52.0 + red_score * 48.0, 0, 255)
    arr_mod[:, :, 1] = np.clip(arr_mod[:, :, 1] + gold_score * 42.0, 0, 255)
    arr_mod[:, :, 2] = np.clip(arr_mod[:, :, 2] + gold_score * 8.0 + red_score * 18.0, 0, 255)

    subj_hdr = enhance_subject_hdr(
        Image.fromarray(arr_mod.astype(np.uint8), "RGB"),
        contrast=1.22, sharpness=1.55, color=1.18, brightness=1.03
    )
    comp = subj_hdr.convert("RGBA")

    bloom_arr = np.zeros((H, W, 4), dtype=np.float32)
    bloom_arr[:, :, 0] = np.clip(gold_score * 255.0 + red_score * 255.0, 0, 255)
    bloom_arr[:, :, 1] = np.clip(gold_score * 210.0 + red_score * 25.0, 0, 255)
    bloom_arr[:, :, 2] = np.clip(gold_score * 60.0 + red_score * 85.0, 0, 255)
    bloom_arr[:, :, 3] = np.clip((gold_score * 0.65 + red_score * 0.85) * 255.0, 0, 255)
    bloom_img = Image.fromarray(bloom_arr.astype(np.uint8), "RGBA").filter(ImageFilter.GaussianBlur(9))
    comp = screen_blend(comp, bloom_img)

    vfx = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vdraw = ImageDraw.Draw(vfx)

    sx, sy = W / 768.0, H / 1024.0
    # Exact horn base-to-tip coordinates on 720x1020 canvas:
    l_horn_base, l_horn_tip = (int(312 * sx), int(105 * sy)), (int(322 * sx), int(44 * sy))
    r_horn_base, r_horn_tip = (int(445 * sx), int(85 * sy)), (int(434 * sx), int(16 * sy))
    nose_xy = (int(395 * sx), int(169 * sy))
    shh_tip = (int(402 * sx), int(198 * sy))
    shh_hand = (int(415 * sx), int(295 * sy))

    rng3 = random.Random(303)
    draw_glowing_orb(vdraw, l_horn_tip[0], l_horn_tip[1], 14, (255, 30, 86), alpha=240)
    draw_glowing_orb(vdraw, r_horn_tip[0], r_horn_tip[1], 14, (255, 30, 86), alpha=240)
    draw_lightning_bolt(vdraw, l_horn_base, l_horn_tip,
                        color_outer=(255, 30, 86, 240), displace=12, width_outer=4, rng=rng3)
    draw_lightning_bolt(vdraw, r_horn_base, r_horn_tip,
                        color_outer=(255, 30, 86, 240), displace=12, width_outer=4, rng=rng3)
    draw_lightning_bolt(vdraw, l_horn_tip, r_horn_tip,
                        color_outer=(74, 222, 128, 220), displace=16, width_outer=3, rng=rng3)

    # Laser visor streak across her red blindfold & glowing red clown nose
    vdraw.line([(int(325 * sx), int(146 * sy)), (int(465 * sx), int(142 * sy))],
               fill=(255, 30, 86, 225), width=4)
    vdraw.line([(int(335 * sx), int(146 * sy)), (int(455 * sx), int(142 * sy))],
               fill=(255, 230, 235, 240), width=1)
    draw_glowing_orb(vdraw, nose_xy[0], nose_xy[1], 9, (255, 30, 86), alpha=210)

    # Acoustic Stealth Waveform ("0.0 dB // SILENT KILL") around her "Shh" Golden Finger
    draw_glowing_orb(vdraw, shh_tip[0], shh_tip[1], 8, (250, 204, 21), alpha=240)
    for r_s, col_s in [(38, (250, 204, 21, 210)), (56, (74, 222, 128, 185)), (74, (255, 30, 86, 145))]:
        vdraw.arc([shh_tip[0] - r_s, shh_tip[1] - r_s, shh_tip[0] + r_s, shh_tip[1] + r_s],
                  start=195, end=345, fill=col_s, width=2)
    eq_x, eq_y = shh_hand[0] + 62, shh_hand[1] - 18
    vdraw.line([(shh_tip[0] + 22, shh_tip[1]), (eq_x - 8, eq_y)], fill=(74, 222, 128, 195), width=1)
    for b_i in range(12):
        bh = int(4 + abs(math.sin(b_i * 0.7)) * 18 * (1.0 - b_i / 14.0))
        bx_i = eq_x + b_i * 7
        col_b = (74, 222, 128, 225) if b_i % 2 == 0 else (250, 204, 21, 225)
        vdraw.rectangle([bx_i, eq_y - bh, bx_i + 4, eq_y + bh], fill=col_b)
    vdraw.text((eq_x, eq_y - 34), "0.0 dB // SILENT KILL", fill=(180, 255, 215, 240), font=get_font(12))

    knuckles = [(258, 495), (282, 502), (310, 508), (334, 514)]
    for kx, ky in knuckles:
        draw_glowing_orb(vdraw, int(kx * sx), int(ky * sy), 6.5, (250, 204, 21), alpha=230)

    vdraw.text((22, int(290 * sy)), "COMMS // JAMMED", fill=(74, 222, 128, 220), font=get_font(11))

    comp = screen_blend(comp, vfx.filter(ImageFilter.GaussianBlur(5)))
    comp = Image.alpha_composite(comp, vfx)

    return apply_foreground_hud_and_vignette(
        comp, "FX-03", "CRIMSON SHINOBI", "SILENT KILL // GOLD ARMOR",
        accent_rgb=(250, 204, 21), secondary_rgb=(255, 30, 86), seed=303
    )


# ==============================================================================
# CARD 4: FX-04 — PLATINUM FROST CYBER-PHANTOM (Eyes + Optic Scanner + Shards)
# ==============================================================================
def build_card_04():
    src_path = os.path.join(SRC_DIR, "media_1792173517582_4f8d61f4.png")
    raw = Image.open(src_path).convert("RGB")
    canvas_rgb = raw.resize((W, H), Image.Resampling.LANCZOS)

    arr = np.array(canvas_rgb, dtype=np.float32)
    R, G, B = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    L = 0.299 * R + 0.587 * G + 0.114 * B
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    # Box-free, organic silhouette segmentation for Card 4:
    # 1) Full black turtleneck sweater & shoulders (no horizontal clipping!)
    sweater = (yy > 432) & (L < 43.5)
    # 2) Anatomically tapered head, right temple hair, and hands polygon (zero square corners!)
    head_hands_poly = Image.new("L", (W, H), 0)
    ImageDraw.Draw(head_hands_poly).polygon([
        (275, 130), (362, 72), (455, 130),  # Top crown
        (468, 195), (464, 295), (448, 375), # Right temple, right ear, right hand outer edge
        (434, 448), (286, 448),             # Wrists/neck base
        (270, 365), (264, 285), (268, 195), # Left hand outer edge, left ear, left temple
    ], fill=255)
    hh_arr = np.array(head_hands_poly, dtype=np.float32) / 255.0
    # 3) Platinum-blonde hair crown strands at top
    hair_halo = ((((xx - 362) / 114.0) ** 2 + ((yy - 168) / 122.0) ** 2) < 1.0) & ((L > 96.0) | (L < 48.0))

    fg_prob = np.clip(np.maximum(hh_arr, (sweater | hair_halo).astype(np.float32)), 0.0, 1.0)
    subj_alpha = Image.fromarray((fg_prob * 255.0).astype(np.uint8), "L")
    subj_alpha = subj_alpha.filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.GaussianBlur(3.2))

    bg_arena = create_cyber_arena_bg(
        accent_rgb=(74, 222, 128),    # PUBG Emerald #4ADE80
        secondary_rgb=(56, 189, 248), # Ice Cyan #38BDF8
        center_xy=(362, 255),
        hex_opacity=55,
        seed=404,
    )

    subj_hdr = enhance_subject_hdr(canvas_rgb, contrast=1.28, sharpness=1.60, color=1.10, brightness=1.04)
    s_arr = np.array(subj_hdr, dtype=np.float32)
    hi_mask = np.clip((L - 155.0) / 85.0, 0.0, 1.0)
    s_arr[:, :, 1] = np.clip(s_arr[:, :, 1] + hi_mask * 14.0, 0, 255)
    s_arr[:, :, 2] = np.clip(s_arr[:, :, 2] + hi_mask * 22.0, 0, 255)
    subj_hdr = Image.fromarray(s_arr.astype(np.uint8), "RGB")

    rim = make_rim_glow_from_mask(subj_alpha, primary_rgb=(74, 222, 128), secondary_rgb=(56, 189, 248), intensity=0.95)
    comp = screen_blend(bg_arena, rim)

    subj_rgba = subj_hdr.copy()
    subj_rgba.putalpha(subj_alpha)
    comp = Image.alpha_composite(comp, subj_rgba)
    comp = screen_blend(comp, rim.filter(ImageFilter.GaussianBlur(2.5)))

    vfx = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vdraw = ImageDraw.Draw(vfx)

    # Exact pupil coordinates on 720x1020 canvas: (325, 256) and (405, 253)
    left_eye = (325, 256)
    right_eye = (405, 253)

    for ex, ey in [left_eye, right_eye]:
        draw_glowing_orb(vdraw, ex, ey, 6.0, (56, 248, 210), alpha=215)
        vdraw.ellipse([ex - 12, ey - 12, ex + 12, ey + 12], outline=(74, 222, 128, 200), width=1)

    scan_y = 255
    vdraw.line([(165, scan_y), (265, scan_y)], fill=(56, 189, 248, 215), width=2)
    vdraw.line([(460, scan_y), (560, scan_y)], fill=(56, 189, 248, 215), width=2)
    fx1, fy1, fx2, fy2 = 232, 145, 492, 415
    bl = 28
    for (cx1, cy1, dx, dy) in [(fx1, fy1, 1, 1), (fx2, fy1, -1, 1), (fx1, fy2, 1, -1), (fx2, fy2, -1, -1)]:
        vdraw.line([(cx1, cy1 + dy * bl), (cx1, cy1), (cx1 + dx * bl, cy1)],
                   fill=(74, 222, 128, 225), width=2)
    vdraw.text((fx1 + 8, fy1 - 18), "OPTIC-ID // CRYPT-04 // VERIFIED", fill=(165, 245, 255, 230), font=get_font(12))

    circuits = [
        [(285, 465), (275, 555), (235, 645), (195, 700)],
        [(440, 465), (452, 555), (490, 645), (535, 700)],
        [(335, 460), (335, 610), (362, 650), (390, 610), (390, 460)],
    ]
    for path_c in circuits:
        vdraw.line(path_c, fill=(74, 222, 128, 125), width=2)
        for px_c, py_c in path_c:
            draw_glowing_orb(vdraw, px_c, py_c, 3.5, (56, 189, 248), alpha=180)

    shards = [
        (115, 210, 32, 25, (56, 189, 248)),
        (605, 195, 36, -30, (74, 222, 128)),
        (95, 430, 42, 48, (74, 222, 128)),
        (625, 420, 40, -42, (56, 189, 248)),
        (135, 640, 28, 15, (56, 189, 248)),
        (595, 625, 30, -20, (74, 222, 128)),
    ]
    for sh_x, sh_y, sh_r, sh_deg, sh_col in shards:
        rad = math.radians(sh_deg)
        p_top = (sh_x + math.cos(rad) * sh_r, sh_y + math.sin(rad) * sh_r)
        p_bot = (sh_x - math.cos(rad) * sh_r, sh_y - math.sin(rad) * sh_r)
        p_l = (sh_x - math.sin(rad) * (sh_r * 0.42), sh_y + math.cos(rad) * (sh_r * 0.42))
        p_r = (sh_x + math.sin(rad) * (sh_r * 0.42), sh_y - math.cos(rad) * (sh_r * 0.42))
        vdraw.polygon([p_top, p_l, p_bot, p_r], fill=(*sh_col, 75), outline=(*sh_col, 235))
        vdraw.line([p_top, p_bot], fill=(255, 255, 255, 215), width=2)
        vdraw.line([p_l, p_r], fill=(*sh_col, 190), width=1)

    comp = screen_blend(comp, vfx.filter(ImageFilter.GaussianBlur(5)))
    comp = Image.alpha_composite(comp, vfx)

    return apply_foreground_hud_and_vignette(
        comp, "FX-04", "FROST PHANTOM", "OPTIC SCAN // CYBER VORTEX",
        accent_rgb=(74, 222, 128), secondary_rgb=(56, 189, 248), seed=404
    )


# ==============================================================================
# CARD 5: FX-05 — SILVER PONYTAIL SHADOW ASSASSIN (Katana Slashes + Octagon Halo)
# ==============================================================================
def build_card_05():
    src_path = os.path.join(SRC_DIR, "media_1792173590644_2e6bb981.png")
    raw = Image.open(src_path).convert("RGB")
    canvas_rgb = raw.resize((W, H), Image.Resampling.LANCZOS)

    arr = np.array(canvas_rgb, dtype=np.float32)
    R, G, B = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    L = 0.299 * R + 0.587 * G + 0.114 * B
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    dress_poly = Image.new("L", (W, H), 0)
    ImageDraw.Draw(dress_poly).polygon([
        (285, 575), (520, 565), (505, 845), (585, 1020), (130, 1020), (245, 795)
    ], fill=255)
    dress_mask = np.array(dress_poly, dtype=np.float32) / 255.0

    bright_fg = np.clip((L - 25.0) / 16.0, 0.0, 1.0)
    fg_prob = np.clip(np.maximum(bright_fg, dress_mask * np.clip((L - 9.0) / 14.0, 0.35, 1.0)), 0.0, 1.0)
    fg_prob = np.where((yy < 155) | (xx < 82) | (xx > 668), 0.0, fg_prob)

    subj_alpha = Image.fromarray((fg_prob * 255.0).astype(np.uint8), "L")
    subj_alpha = subj_alpha.filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.GaussianBlur(3.0))

    bg_arena = create_cyber_arena_bg(
        accent_rgb=(74, 222, 128),     # PUBG Neon Emerald #4ADE80
        secondary_rgb=(226, 232, 240), # Cyber Blade Silver #E2E8F0
        center_xy=(335, 315),
        hex_opacity=48,
        seed=505,
    )

    sanctuary = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(sanctuary)
    cx_s, cy_s = 335, 315
    for r_oct, rot_deg, col_o, w_o in [
        (210, 22.5, (74, 222, 128, 210), 3),
        (240, 0.0, (226, 232, 240, 175), 2),
        (170, 0.0, (74, 222, 128, 160), 2),
    ]:
        pts_o = [
            (cx_s + r_oct * math.cos(math.radians(45 * k + rot_deg)),
             cy_s + r_oct * math.sin(math.radians(45 * k + rot_deg)))
            for k in range(8)
        ]
        sdraw.polygon(pts_o, outline=col_o, width=w_o)

    slashes = [
        ((55, 680), (665, 110), (74, 222, 128)),
        ((65, 120), (660, 690), (226, 232, 240)),
    ]
    for (x1, y1), (x2, y2), col_sl in slashes:
        sdraw.line([(x1, y1), (x2, y2)], fill=(*col_sl, 185), width=14)
        sdraw.line([(x1, y1), (x2, y2)], fill=(255, 255, 255, 245), width=4)

    bg_arena = screen_blend(bg_arena, sanctuary.filter(ImageFilter.GaussianBlur(8)))
    bg_arena = Image.alpha_composite(bg_arena, sanctuary)

    subj_hdr = enhance_subject_hdr(canvas_rgb, contrast=1.24, sharpness=1.55, color=1.15, brightness=1.05)

    rim = make_rim_glow_from_mask(subj_alpha, primary_rgb=(74, 222, 128), secondary_rgb=(240, 248, 255), intensity=0.92)
    comp = screen_blend(bg_arena, rim)

    subj_rgba = subj_hdr.copy()
    subj_rgba.putalpha(subj_alpha)
    comp = Image.alpha_composite(comp, subj_rgba)
    comp = screen_blend(comp, rim.filter(ImageFilter.GaussianBlur(2.2)))

    vfx = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vdraw = ImageDraw.Draw(vfx)

    sx, sy = W / 682.0, H / 1024.0
    # Subtle pinpoint emerald glint right on her irises (preserving her smoky eye makeup)
    draw_glowing_orb(vdraw, 326, 274, 3.2, (74, 222, 128), alpha=185)
    draw_glowing_orb(vdraw, 389, 252, 2.8, (74, 222, 128), alpha=170)

    # Energy arc sweeping along her silver ponytail on the left
    vdraw.arc([85, 240, 295, 590], start=115, end=255, fill=(74, 222, 128, 215), width=3)
    vdraw.arc([72, 230, 305, 605], start=125, end=245, fill=(226, 232, 240, 185), width=2)

    # Diamond Assassin Reticle near her silver earring / neck touch
    ear_xy = (int(262 * sx), int(382 * sy))
    draw_glowing_orb(vdraw, ear_xy[0], ear_xy[1], 7.5, (240, 250, 255), alpha=235)
    r_d = 26
    vdraw.polygon([
        (ear_xy[0], ear_xy[1] - r_d),
        (ear_xy[0] + r_d, ear_xy[1]),
        (ear_xy[0], ear_xy[1] + r_d),
        (ear_xy[0] - r_d, ear_xy[1]),
    ], outline=(74, 222, 128, 220), width=2)
    vdraw.text((ear_xy[0] - 185, ear_xy[1] - 8), "BLADE-05 // LETHAL", fill=(200, 255, 225, 230), font=get_font(12))

    vdraw.line([(295, 590), (345, 765), (290, 910)], fill=(74, 222, 128, 130), width=2)
    vdraw.line([(465, 585), (425, 760), (470, 910)], fill=(226, 232, 240, 120), width=2)

    comp = screen_blend(comp, vfx.filter(ImageFilter.GaussianBlur(5)))
    comp = Image.alpha_composite(comp, vfx)

    return apply_foreground_hud_and_vignette(
        comp, "FX-05", "SHADOW ASSASSIN", "KATANA SANCTUARY // SILVER EDGE",
        accent_rgb=(74, 222, 128), secondary_rgb=(226, 232, 240), seed=505
    )


def main():
    builders = [
        ("card_01.png", build_card_01),
        ("card_02.png", build_card_02),
        ("card_03.png", build_card_03),
        ("card_04.png", build_card_04),
        ("card_05.png", build_card_05),
    ]
    for filename, fn in builders:
        print(f"Generating {filename}...")
        img = fn()
        out_path = os.path.join(OUT_DIR, filename)
        prev_path = os.path.join(PREVIEW_DIR, f"preview_{filename}")
        img.save(out_path, "PNG", optimize=True)
        shutil.copyfile(out_path, prev_path)
        print(f"  Saved -> {out_path} ({img.size})")

if __name__ == "__main__":
    main()
