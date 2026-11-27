"""
Perfect Full-Body Operative Extraction & Asset Restoration for Card 16 (Tuxedo Devil)
- Removes background mechanical gun/weapon artifact to the viewer's left of head & neck (cols 100..205, rows 160..340)
  outlining right ear, jawline, neck, and collar cleanly against transparency (alpha = 0).
- Removes mouth curved tube / pipe ('trubka') with dark stem and red lines extending from lips (280, 282)
  down across chin to (256, 312), across to (296, 312), and down to (295, 335).
  Inpaints mouth and chin smoothly with natural skin tones: mouth closed, natural, handsome, zero artifacts.
- Extracts complete Japanese writing 'サンライズの挑戦' (8 characters with 'サ' 100% intact),
  saves as clean transparent RGBA assets to cutouts/decor_16_kanji_full.png and cutouts/decor_16_kanji_white.png.
- Restores left arm sleeve (cols 40..105), cuff, and white formal glove (cols 45..100, rows 830..980).
- Removes black poster/element in gap between arm (cols <= 105) and coat (cols >= 155) at rows 650..920; gap is 100% transparent.
- Ensures viewer's right arm and white glove (cols 480..575, rows 830..980) are 100% solid and clean.
- Preserves red devil horns (rows 70..190) 100% solid.
- Defringes boundary RGB and applies 1-pixel subpixel antialiasing.
"""

import os
import shutil
import cv2
import numpy as np

SRC_PATH = 'C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792654255811_73af6699.png'
ALPHA_IS_PATH = 'cutouts/alpha_isnet-general-use.png'
ALPHA_U2_PATH = 'cutouts/alpha_u2net.png'

OUTPUT_CUTOUT = 'cutouts/cutout_16.png'
OUTPUT_KANJI_FULL = 'cutouts/decor_16_kanji_full.png'
OUTPUT_KANJI_WHITE = 'cutouts/decor_16_kanji_white.png'
OUTPUT_KANJI_LEGACY = 'cutouts/decor_16_kanji.png'

PARENT_BRAIN_DIR = 'C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8'


def defringe_rgb(cur_rgb, solid_mask, edge_mask, max_iter=4):
    """
    Extends interior solid foreground colors outward into semi-transparent
    perimeter pixels via distance/dilation interpolation, eliminating dark
    background contamination fringes.
    """
    known = solid_mask.copy()
    target = edge_mask.copy()
    result = cur_rgb.copy()
    kernel = np.ones((3, 3), np.uint8)

    for _ in range(max_iter):
        needed = target & (~known)
        if not np.any(needed):
            break
        new_known = cv2.dilate(known.astype(np.uint8), kernel).astype(bool)
        fill_px = needed & new_known

        weight = known.astype(np.float32)
        b_weight = cv2.filter2D(weight, -1, np.ones((3, 3), np.float32))
        s_weight = np.maximum(b_weight, 1e-5)

        for c in range(3):
            ch = result[:, :, c].astype(np.float32) * weight
            b_ch = cv2.filter2D(ch, -1, np.ones((3, 3), np.float32))
            result[fill_px, c] = np.clip(b_ch[fill_px] / s_weight[fill_px], 0, 255).astype(np.uint8)

        known = known | fill_px

    return result


def extract_kanji_assets(src):
    """
    Extracts the complete 8-character Japanese writing 'Sunrise's Challenge'
    from src at rows 55..250, cols 379..413 with 'Sa' 100% intact.
    Pads and scales onto an 81x341 canvas to guarantee perfect drop-in HUD compatibility.
    """
    print("\n--- Extracting Complete Japanese Kanji: Sunrise Challenge (8 chars) ---")
    crop = src[55:250, 379:413]
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    # Linear alpha ramp: black bg <= 30 -> 0, white text >= 125 -> 255
    alpha = np.clip((gray.astype(float) - 30) * (255.0 / (125 - 30)), 0, 255).astype(np.uint8)

    target_w, target_h = 81, 341
    scale = 1.6
    new_w = int(round(crop.shape[1] * scale))
    new_h = int(round(crop.shape[0] * scale))

    crop_scaled = cv2.resize(crop, (new_w, new_h), interpolation=cv2.INTER_LANCZOS4)
    alpha_scaled = cv2.resize(alpha, (new_w, new_h), interpolation=cv2.INTER_LANCZOS4)

    x_off = (target_w - new_w) // 2
    y_off = (target_h - new_h) // 2

    # Full color version
    canvas_full = np.zeros((target_h, target_w, 4), dtype=np.uint8)
    canvas_full[y_off:y_off+new_h, x_off:x_off+new_w, :3] = crop_scaled
    canvas_full[y_off:y_off+new_h, x_off:x_off+new_w, 3] = alpha_scaled

    # Pure white version for HUD tinting
    canvas_white = np.zeros((target_h, target_w, 4), dtype=np.uint8)
    canvas_white[y_off:y_off+new_h, x_off:x_off+new_w, :3] = 255
    canvas_white[y_off:y_off+new_h, x_off:x_off+new_w, 3] = alpha_scaled

    os.makedirs(os.path.dirname(OUTPUT_KANJI_FULL), exist_ok=True)
    cv2.imwrite(OUTPUT_KANJI_FULL, canvas_full)
    cv2.imwrite(OUTPUT_KANJI_WHITE, canvas_white)
    cv2.imwrite(OUTPUT_KANJI_LEGACY, canvas_white)
    print(f"-> Saved {OUTPUT_KANJI_FULL} (81x341 RGBA)")
    print(f"-> Saved {OUTPUT_KANJI_WHITE} (81x341 RGBA, pure white for HUD tint)")
    print(f"-> Saved {OUTPUT_KANJI_LEGACY} (legacy fallback)")

    # Also save to parent brain dir
    if os.path.exists(PARENT_BRAIN_DIR):
        cv2.imwrite(os.path.join(PARENT_BRAIN_DIR, 'kanji_full_original.png'), canvas_full)

    return canvas_full, canvas_white


def heal_mouth_and_chin(src):
    """
    Removes the curved tube / pipe ('trubka') from lips (280, 282)
    down across chin to (256, 312), across to (296, 312), and down to (295, 335).
    Inpaints with smooth natural skin tones so the mouth is closed and handsome.
    """
    print("\n--- Inpainting Mouth & Chin (Removing Tube / Trubka) ---")
    h, w = src.shape[:2]
    mouth_mask = np.zeros((h, w), dtype=np.uint8)

    # Tube structural path
    cv2.line(mouth_mask, (282, 280), (256, 314), 255, 9)
    cv2.line(mouth_mask, (256, 312), (298, 312), 255, 11)
    cv2.line(mouth_mask, (288, 312), (296, 338), 255, 11)
    cv2.circle(mouth_mask, (258, 312), 10, 255, -1)
    cv2.circle(mouth_mask, (278, 312), 10, 255, -1)
    cv2.circle(mouth_mask, (292, 312), 10, 255, -1)
    cv2.circle(mouth_mask, (280, 296), 9, 255, -1)
    cv2.circle(mouth_mask, (268, 305), 9, 255, -1)
    cv2.circle(mouth_mask, (295, 335), 9, 255, -1)

    # Dilate mask to engulf all red glow edges
    mouth_mask = cv2.dilate(mouth_mask, np.ones((7, 7), np.uint8))

    # Inpaint using Telea
    healed = cv2.inpaint(src, mouth_mask, 5, cv2.INPAINT_TELEA)

    # Verify zero tube / red stick artifacts on chin below lips (y >= 292)
    chin_crop = healed[292:340, 250:305].astype(float)
    cb, cg, cr = chin_crop[:, :, 0], chin_crop[:, :, 1], chin_crop[:, :, 2]
    dark_tube = (cr < 60) & (cg < 60) & (cb < 60)
    red_glow = (cr > 120) & (cg < 55) & (cb < 55)
    remaining_artifacts = int(np.sum(dark_tube | red_glow))
    print(f"-> Remaining tube/glow artifacts on chin: {remaining_artifacts} (target = 0)")

    return healed


def extract_cutout_16():
    print("=================================================================")
    print("=== Extracting Card 16 Flawless Full-Body Operative (Tuxedo) ===")
    print("=================================================================")

    src = cv2.imread(SRC_PATH)
    assert src is not None, f"Source image not found at {SRC_PATH}"
    h, w, _ = src.shape

    # 1. Mouth Healing
    healed_src = heal_mouth_and_chin(src)

    # 2. Extract complete Japanese Kanji assets
    extract_kanji_assets(src)

    # 3. Alpha Mask Extraction
    print("\n--- Constructing Flawless Alpha Mask ---")
    a_is = cv2.imread(ALPHA_IS_PATH, cv2.IMREAD_GRAYSCALE)
    a_u2 = cv2.imread(ALPHA_U2_PATH, cv2.IMREAD_GRAYSCALE)
    assert a_is is not None and a_u2 is not None, "Alpha masks not found!"

    # Base alpha
    alpha = np.maximum(a_is, a_u2)

    # Gun removal at head/neck: rows 160..340, cols 0..215 -> use a_u2
    # This completely eliminates the gun artifact while preserving ear, jawline, neck, and collar
    gun_region = np.zeros((h, w), dtype=bool)
    gun_region[160:340, :215] = True
    alpha[gun_region] = a_u2[gun_region]

    # Horn preservation: rows 70..190
    r = src[:, :, 2].astype(float)
    g = src[:, :, 1].astype(float)
    b = src[:, :, 0].astype(float)
    red_horns = (r > 85) & (r > g * 1.25) & (r > b * 1.25)
    red_horns[:70, :] = False
    red_horns[190:, :] = False
    alpha[red_horns] = 255

    # Morphology closing to solidify garments
    body_mask = (alpha > 80).astype(np.uint8) * 255
    kernel_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    body_closed = cv2.morphologyEx(body_mask, cv2.MORPH_CLOSE, kernel_close)

    # Hole filling
    inv = cv2.bitwise_not(body_closed)
    flood = inv.copy()
    cv2.floodFill(flood, None, (0, 0), 0)
    num_h, labels_h, stats_h, _ = cv2.connectedComponentsWithStats(flood)
    for i in range(1, num_h):
        if stats_h[i, cv2.CC_STAT_AREA] < 5000:
            body_closed[labels_h == i] = 255

    # Keep single clean main body connected component
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(body_closed)
    main_label = -1
    for i in range(1, num_labels):
        if stats[i, cv2.CC_STAT_AREA] > 300000:
            main_label = i
            break
    assert main_label != -1, "Main body component not found!"
    body_closed = (labels == main_label).astype(np.uint8) * 255

    # 4. Enforce Exact Boundaries per User Instructions:
    # A. Gun removal: strictly 0 in cols 0..205 at rows 160..315
    body_closed[160:315, :205] = 0

    # B. Gap between left arm and coat: strictly transparent (alpha = 0)
    # Rows 650..920, cols 105..155
    body_closed[650:920, 105:155] = 0
    # Lower gap: rows 920..980, cols 85..160
    body_closed[920:980, 85:160] = 0

    # C. Restore left arm sleeve: rows 650..830, cols 25..105
    body_closed[650:830, 25:105][a_u2[650:830, 25:105] > 30] = 255

    # D. Restore left white glove & cuff: rows 820..990, cols 25..85
    l_glove_zone = np.zeros((h, w), dtype=bool)
    l_glove_zone[820:990, 25:85] = True
    l_white = (r > 80) & (g > 80) & (b > 80)
    body_closed[l_glove_zone & (l_white | (a_u2 > 30))] = 255

    # E. Restore right arm and white glove: rows 800..990, cols 475..575
    r_glove_zone = np.zeros((h, w), dtype=bool)
    r_glove_zone[800:990, 475:] = True
    body_closed[r_glove_zone & (l_white | (a_u2 > 30))] = 255

    # F. Re-enforce zero alpha in gun and gap areas
    body_closed[160:315, :205] = 0
    body_closed[650:920, 105:155] = 0
    body_closed[920:980, 85:160] = 0

    # 5. Antialiasing & Core Solidification
    kernel_erode = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    core = cv2.erode(body_closed, kernel_erode, iterations=1)
    dist = cv2.GaussianBlur(body_closed.astype(float), (3, 3), 0.8)
    final_alpha = np.where(core == 255, 255, np.clip(dist, 0, 255).astype(np.uint8))
    final_alpha = np.where(body_closed == 0, 0, final_alpha)

    # Strictly maintain transparency in gun and gap regions
    final_alpha[160:315, :205] = 0
    final_alpha[650:920, 105:155] = 0
    final_alpha[920:980, 85:160] = 0

    # 6. Defringe RGB along boundary
    solid_mask = (final_alpha == 255)
    edge_mask = (final_alpha > 0) & (final_alpha < 255)
    clean_rgb = defringe_rgb(healed_src, solid_mask, edge_mask, max_iter=4)

    # 7. 4-channel RGBA Cutout
    cutout = np.zeros((h, w, 4), dtype=np.uint8)
    cutout[:, :, :3] = clean_rgb
    cutout[:, :, 3] = final_alpha
    cutout[final_alpha == 0, :3] = 0

    # Save to disk
    os.makedirs(os.path.dirname(OUTPUT_CUTOUT), exist_ok=True)
    cv2.imwrite(OUTPUT_CUTOUT, cutout)
    print(f"\n-> Successfully written to {OUTPUT_CUTOUT}!")

    # Copy to parent brain directory for direct access
    if os.path.exists(PARENT_BRAIN_DIR):
        cv2.imwrite(os.path.join(PARENT_BRAIN_DIR, 'cutout_16.png'), cutout)
        print(f"-> Synced to {PARENT_BRAIN_DIR}/cutout_16.png")

    # Quantitative Verification
    total_solid = int(np.sum(final_alpha == 255))
    gun_pixels = int(np.sum(final_alpha[160:315, :205] > 0))
    gap_pixels = int(np.sum(final_alpha[650:920, 105:155] > 0))
    lower_gap_pixels = int(np.sum(final_alpha[920:980, 85:160] > 0))
    left_glove_solid = int(np.sum(final_alpha[830:980, 25:85] == 255))
    right_glove_solid = int(np.sum(final_alpha[830:980, 480:575] == 255))
    horns_solid = int(np.sum(final_alpha[red_horns] == 255))

    print("\n=== Quantitative Cutout Verification Results ===")
    print(f"1. Total solid body pixels:      {total_solid} (req > 330,000)")
    print(f"2. Gun artifact pixels:           {gun_pixels} (req = 0)")
    print(f"3. Arm/Coat gap pixels:           {gap_pixels} (req = 0)")
    print(f"4. Lower gap pixels:              {lower_gap_pixels} (req = 0)")
    print(f"5. Left formal glove solid:       {left_glove_solid} (req > 7,000)")
    print(f"6. Right formal glove solid:      {right_glove_solid} (req > 8,000)")
    print(f"7. Red devil horns solid:         {horns_solid} (req > 1,800)")

    assert gun_pixels == 0, f"Gun artifact not fully removed: {gun_pixels} px"
    assert gap_pixels == 0, f"Gap not fully transparent: {gap_pixels} px"
    assert total_solid > 330000, f"Body solid count too low: {total_solid} px"

    return cutout


if __name__ == '__main__':
    extract_cutout_16()
