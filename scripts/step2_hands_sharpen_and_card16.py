"""
Step 2 of Card 16 (Tuxedo Devil) Restoration:
Natural Gloved Hands Alpha Integration, HD Character Sharpening & Card 16 Compositing
"""

import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'

import shutil
import subprocess
import sys
import cv2
import numpy as np

STEP1_CUTOUT_PATH = 'cutouts/step1_body_cutout.png'
HAND_L_PATH = 'cutouts/debug_arm_inspect/tight_hand_l.png'
HAND_R_PATH = 'cutouts/debug_arm_inspect/tight_hand_r.png'

OUTPUT_CUTOUT = 'cutouts/cutout_16.png'
CARD_16_PATH = 'frontend/public/images/cards/card_16.png'
PARENT_BRAIN_DIR = 'C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8'
COMMENT_ANALYSIS_DIR = 'cutouts/comment_analysis'


def defringe_rgb(cur_rgb, solid_mask, edge_mask, max_iter=4):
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


def clean_gloved_hand(hand_rgba):
    """
    Cleans 4-channel RGBA gloved hand:
    - Removes any white background web/halo in the thumb-index cleft or along the outer perimeter
      (where luma >= 228 or alpha < 220).
    - Keeps only the main hand connected component.
    - Erodes by 1px with a 3x3 ellipse and applies 3x3 Gaussian blur for smooth 1px antialiasing.
    - Darkens the outermost 2px rim of the white glove RGB (0.82 * rgb) for a crisp leather
      shadow contour against the dark green card background.
    """
    rgb = hand_rgba[:, :, :3].copy()
    a = hand_rgba[:, :, 3].copy()

    luma = 0.299 * rgb[:, :, 2] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 0]
    solid = (a >= 220) & (luma < 228)
    mask = solid.astype(np.uint8) * 255

    # Keep only the main connected component (eliminates stray floating edge pixels)
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    best_label = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    mask = (labels == best_label).astype(np.uint8) * 255

    # Erode 1px and apply smooth 1px Gaussian antialiasing
    k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    mask_eroded = cv2.erode(mask, k3, iterations=1)
    core = cv2.erode(mask_eroded, k3, iterations=1)
    blur = cv2.GaussianBlur(mask_eroded.astype(np.float32), (3, 3), 0.8)
    final_a = np.where(core == 255, 255, np.clip(blur, 0, 255).astype(np.uint8))
    final_a[mask_eroded == 0] = 0

    # Defringe outer edge pixels from clean interior glove pixels
    rgb = defringe_rgb(rgb, core == 255, (final_a > 0) & (core == 0), max_iter=3)

    # Darken outermost 2px rim of the white glove portion (rows > 28) by 0.82
    dist = cv2.distanceTransform((final_a > 0).astype(np.uint8), cv2.DIST_L2, 3)
    rim = (dist > 0) & (dist <= 2.2)
    rim[:28, :] = False
    for c in range(3):
        rgb[:, :, c] = np.where(rim, (rgb[:, :, c].astype(np.float32) * 0.82).astype(np.uint8), rgb[:, :, c])

    return np.dstack([rgb, final_a])


def enhance_character_hd_clarity(cutout_rgba):
    """
    Applies high-definition clarity and local contrast enhancement to the character RGB:
    1. LAB color space CLAHE (clipLimit=1.6, tileGridSize=(8,8)) blended at 35% strength.
    2. Crisp Unsharp Masking (sigma=1.0, amount=0.55 globally; amount=0.70 on face,
       sunglasses text 'pubg mopilE', smoking pipe 'trubichka', white collar, tie, and lapels
       in rows 140..550, cols 100..470).
    3. Outer 2px alpha boundary defringing so sharpening never creates a bright edge halo.
    """
    rgb = cutout_rgba[:, :, :3].copy()
    alpha = cutout_rgba[:, :, 3].copy()

    # 1. Subtle local contrast via CLAHE in LAB space
    lab = cv2.cvtColor(rgb, cv2.COLOR_BGR2LAB)
    l_orig = lab[:, :, 0].astype(np.float32)
    clahe = cv2.createCLAHE(clipLimit=1.6, tileGridSize=(8, 8))
    l_clahe = clahe.apply(lab[:, :, 0]).astype(np.float32)
    lab[:, :, 0] = np.clip(0.65 * l_orig + 0.35 * l_clahe, 0, 255).astype(np.uint8)
    rgb_clahe = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)

    # 2. Unsharp Masking (0.55 globally, 0.70 on face/pipe/collar/tie/lapels)
    # Brighten and clean glass reflection inside the smoking pipe ("trubichka") bowl (rows 282..308, cols 216..238)
    pipe_roi = rgb_clahe[282:309, 216:238].astype(np.float32)
    pipe_luma = 0.299 * pipe_roi[:, :, 2] + 0.587 * pipe_roi[:, :, 1] + 0.114 * pipe_roi[:, :, 0]
    glass_spec = np.clip((pipe_luma - 55.0) / 85.0, 0.0, 1.0)[:, :, None]
    rgb_clahe[282:309, 216:238] = np.clip(pipe_roi * (1.0 + 0.22 * glass_spec) + 12.0 * glass_spec, 0, 255).astype(np.uint8)

    blurred = cv2.GaussianBlur(rgb_clahe, (0, 0), 1.0)
    sharp_global = cv2.addWeighted(rgb_clahe, 1.55, blurred, -0.55, 0)
    sharp_focus = cv2.addWeighted(rgb_clahe, 1.70, blurred, -0.70, 0)

    # Smooth feather mask for the upper focal region (rows 140..550, cols 100..470)
    focus_mask = np.zeros(alpha.shape, dtype=np.float32)
    focus_mask[140:550, 100:470] = 1.0
    focus_mask = cv2.GaussianBlur(focus_mask, (21, 21), 7.0)[:, :, None]

    enhanced_rgb = np.clip(
        sharp_global.astype(np.float32) * (1.0 - focus_mask) +
        sharp_focus.astype(np.float32) * focus_mask,
        0, 255
    ).astype(np.uint8)

    # 3. Protect outer 3px boundary from any sharpening halo via defringe_rgb
    k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    inner_solid = cv2.erode((alpha == 255).astype(np.uint8) * 255, k3, iterations=3) == 255
    outer_rim = (alpha > 0) & (~inner_solid)

    # Keep unsharpened CLAHE RGB on the 3px outer rim, then defringe any partial-alpha or rim edge
    enhanced_rgb[outer_rim] = rgb_clahe[outer_rim]
    enhanced_rgb = defringe_rgb(enhanced_rgb, inner_solid, outer_rim, max_iter=6)
    enhanced_rgb[alpha == 0] = 0

    out = np.dstack([enhanced_rgb, alpha])
    return out


def build_step2():
    print("==================================================================")
    print("=== Step 2: Gloved Hands Integration, HD Clarity & Card 16     ===")
    print("==================================================================")

    assert os.path.exists(STEP1_CUTOUT_PATH), f"Missing {STEP1_CUTOUT_PATH}"
    cutout = cv2.imread(STEP1_CUTOUT_PATH, cv2.IMREAD_UNCHANGED)
    assert cutout is not None and cutout.shape == (1024, 575, 4), "Invalid step1 cutout!"

    hl_raw = cv2.imread(HAND_L_PATH, cv2.IMREAD_UNCHANGED)
    hr_raw = cv2.imread(HAND_R_PATH, cv2.IMREAD_UNCHANGED)
    assert hl_raw is not None and hr_raw is not None, "Missing tight_hand_l/r!"

    hl_clean = clean_gloved_hand(hl_raw)
    hr_clean = clean_gloved_hand(hr_raw)

    # 1. Left Hand Placement (Viewer's left / Character's right hand):
    # Smoothly widen/taper the left tuxedo sleeve in rows 720..836 so its cuff matches the wrist width
    for y in range(720, 837):
        t = (y - 720) / (836.0 - 720.0)
        target_max = int(round(71 * (1.0 - t) + 60 * t))
        cur_xs = np.where(cutout[y, :80, 3] > 128)[0]
        if len(cur_xs) > 0:
            cur_max = int(cur_xs.max())
            sample_rgb = cutout[y, max(0, cur_max - 6):cur_max, :3].mean(axis=0).astype(np.uint8)
            for x in range(cur_max, target_max + 1):
                cutout[y, x, :3] = sample_rgb
                cutout[y, x, 3] = 255
            if target_max + 1 < 80:
                cutout[y, target_max + 1, :3] = sample_rgb
                cutout[y, target_max + 1, 3] = 128

    # Scale left gloved hand to (58, 172) and tuck wrist cuff seamlessly under left sleeve at y=812..984, x=6..64
    hl_sc = cv2.resize(hl_clean[:, :77], (58, 172), interpolation=cv2.INTER_LANCZOS4)
    cutout[834:846, 0:68] = 0
    for dy in range(17, 172):
        y = 812 + dy
        for dx in range(58):
            x = 6 + dx
            ha = hl_sc[dy, dx, 3]
            if dy < 22:
                if ha > 0 and cutout[y, x, 3] > 128:
                    w = (dy - 17) / 5.0
                    cutout[y, x, :3] = (cutout[y, x, :3] * (1.0 - w) + hl_sc[dy, dx, :3] * w).astype(np.uint8)
            else:
                cutout[y, x, :3] = hl_sc[dy, dx, :3]
                cutout[y, x, 3] = ha

    # 2. Right Hand Placement (Viewer's right / Character's left hand):
    # Scale right gloved hand to (86, 172) and tuck wrist cuff seamlessly under right sleeve at y=829..1001, x=489..575
    hr_sc = cv2.resize(hr_clean[:, :93], (86, 172), interpolation=cv2.INTER_LANCZOS4)
    cutout[852:866, 495:575] = 0
    for dy in range(18, 172):
        y = 829 + dy
        if y >= 1024:
            continue
        for dx in range(86):
            x = 489 + dx
            if x >= 575:
                continue
            ha = hr_sc[dy, dx, 3]
            if dy < 23:
                if ha > 0 and cutout[y, x, 3] > 128:
                    w = (dy - 18) / 5.0
                    cutout[y, x, :3] = (cutout[y, x, :3] * (1.0 - w) + hr_sc[dy, dx, :3] * w).astype(np.uint8)
            else:
                cutout[y, x, :3] = hr_sc[dy, dx, :3]
                cutout[y, x, 3] = ha

    # 3. Apply HD Character Clarity & Sharpening
    print("-> Applying LAB CLAHE + Unsharp Mask HD clarity enhancement...")
    final_cutout = enhance_character_hd_clarity(cutout)

    # Save final cutout_16.png and sync to parent brain directory
    os.makedirs(os.path.dirname(OUTPUT_CUTOUT), exist_ok=True)
    cv2.imwrite(OUTPUT_CUTOUT, final_cutout)
    print(f"-> Saved {OUTPUT_CUTOUT} ({final_cutout.shape[1]}x{final_cutout.shape[0]} RGBA)")

    if os.path.exists(PARENT_BRAIN_DIR):
        brain_cutout = os.path.join(PARENT_BRAIN_DIR, 'cutout_16.png')
        cv2.imwrite(brain_cutout, final_cutout)
        print(f"-> Synced {brain_cutout}")

    # 4. Run Card 16 Generator (remove stale background collage cache first so inpainting uses latest cutout)
    bg_cache = 'cutouts/card_16_bg_collage.png'
    if os.path.exists(bg_cache):
        os.remove(bg_cache)
    print("-> Running scripts/generate_efootball_pubg_cards.py 16 ...")
    subprocess.run([sys.executable, 'scripts/generate_efootball_pubg_cards.py', '16'], check=True)

    assert os.path.exists(CARD_16_PATH), f"Card 16 not found at {CARD_16_PATH}"
    if os.path.exists(PARENT_BRAIN_DIR):
        brain_card = os.path.join(PARENT_BRAIN_DIR, 'card_16.png')
        shutil.copy2(CARD_16_PATH, brain_card)
        print(f"-> Synced {brain_card}")

    # 5. Save Close-up Verification Crops of All 6 Comment Regions from card_16.png
    card = cv2.imread(CARD_16_PATH)
    assert card is not None, "Failed to read generated card_16.png"
    ch, cw, _ = card.shape
    print(f"-> Generated card_16.png dimensions: {cw}x{ch}")

    os.makedirs(COMMENT_ANALYSIS_DIR, exist_ok=True)
    # Scale coordinates proportionally if card is 1024x1024 (or other resolution)
    # Wait: let's inspect where the character is placed on card_16.png and crop accurately!
    # We will save crops covering each target region on card_16.png:
    # Let's check ch, cw first: card_16.png is 768x1024 or 575x1024 or 1024x1024
    sx = cw / 575.0
    sy = ch / 1024.0

    def save_crop(name, y1, y2, x1, x2):
        cy1, cy2 = max(0, int(round(y1 * sy))), min(ch, int(round(y2 * sy)))
        cx1, cx2 = max(0, int(round(x1 * sx))), min(cw, int(round(x2 * sx)))
        path = os.path.join(COMMENT_ANALYSIS_DIR, name)
        cv2.imwrite(path, card[cy1:cy2, cx1:cx2])
        print(f"   Saved {path} ({cx2 - cx1}x{cy2 - cy1})")

    save_crop('final_check_1_head_pipe.png', 70, 390, 120, 455)
    save_crop('final_check_2_collar_tie_shoulders.png', 310, 580, 45, 530)
    save_crop('final_check_3_left_hand.png', 650, 920, 40, 220)
    save_crop('final_check_4_right_hand.png', 650, 920, 380, 560)
    save_crop('final_check_5_coat_symmetry.png', 560, 960, 40, 560)

    return final_cutout


if __name__ == '__main__':
    build_step2()
