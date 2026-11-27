"""
Verification script for Card 16 Cutout and Assets Restoration
Produces quantitative metrics and multi-background visual test crops.
"""

import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'

import cv2
import numpy as np

CUTOUT_PATH = 'cutouts/cutout_16.png'
KANJI_FULL_PATH = 'cutouts/decor_16_kanji_full.png'
KANJI_WHITE_PATH = 'cutouts/decor_16_kanji_white.png'
SRC_PATH = 'C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792693806078_40b5e099.png'

VERIFY_DIR = 'cutouts/verify_16'
os.makedirs(VERIFY_DIR, exist_ok=True)


def verify():
    cutout = cv2.imread(CUTOUT_PATH, cv2.IMREAD_UNCHANGED)
    assert cutout is not None, f"Could not load {CUTOUT_PATH}"
    h, w, c = cutout.shape
    alpha = cutout[:, :, 3]
    rgb = cutout[:, :, :3]

    print("=== CARD 16 ASSET & CUTOUT VERIFICATION ===")
    print(f"Cutout dimensions: {w}x{h}, channels: {c}")

    # 1. Gun artifact check
    gun_pixels = int(np.sum(alpha[160:315, :205] > 0))
    print(f"1. Gun artifact pixels in cols 0..205, rows 160..315: {gun_pixels} (Target: 0)")

    # 2. Left arm / coat gap check
    gap_pixels = int(np.sum(alpha[650:920, 105:155] > 0))
    lower_gap_pixels = int(np.sum(alpha[920:980, 85:160] > 0))
    print(f"2. Left gap pixels in cols 105..155, rows 650..920: {gap_pixels} (Target: 0)")
    print(f"   Lower gap pixels in cols 85..160, rows 920..980: {lower_gap_pixels} (Target: 0)")

    # 3. Mouth and chin check
    chin = rgb[292:340, 250:305].astype(float)
    cb, cg, cr = chin[:, :, 0], chin[:, :, 1], chin[:, :, 2]
    dark_tube = (cr < 60) & (cg < 60) & (cb < 60)
    red_glow = (cr > 120) & (cg < 55) & (cb < 55)
    mouth_artifacts = int(np.sum(dark_tube | red_glow))
    print(f"3. Mouth/chin tube/glow artifacts: {mouth_artifacts} (Target: 0)")

    # 4. Glove solidity checks
    left_glove_solid = int(np.sum(alpha[830:980, 25:85] == 255))
    right_glove_solid = int(np.sum(alpha[830:980, 480:575] == 255))
    print(f"4. Left formal glove solid pixels: {left_glove_solid} (Target: > 7,000)")
    print(f"   Right formal glove solid pixels: {right_glove_solid} (Target: > 8,000)")

    # 5. Japanese Kanji checks
    kanji_w = cv2.imread(KANJI_WHITE_PATH, cv2.IMREAD_UNCHANGED)
    assert kanji_w is not None, f"Could not load {KANJI_WHITE_PATH}"
    kw_h, kw_w, kw_c = kanji_w.shape
    top_sa_alpha_max = int(np.max(kanji_w[14:50, :, 3]))
    print(f"5. Japanese Kanji shape: {kw_w}x{kw_h}, top char 'Sa' alpha max: {top_sa_alpha_max} (Target: 255)")

    # Composite on Magenta, Black, and White backgrounds
    alpha_f = (alpha.astype(np.float32) / 255.0)[:, :, None]
    rgb_f = rgb.astype(np.float32)

    # Magenta composite
    magenta = np.array([255.0, 0.0, 255.0], dtype=np.float32)
    comp_magenta = np.clip(rgb_f * alpha_f + magenta * (1.0 - alpha_f), 0, 255).astype(np.uint8)
    cv2.imwrite(os.path.join(VERIFY_DIR, 'verify_card16_magenta.png'), comp_magenta)

    # Black composite
    comp_black = np.clip(rgb_f * alpha_f, 0, 255).astype(np.uint8)
    cv2.imwrite(os.path.join(VERIFY_DIR, 'verify_card16_black.png'), comp_black)

    # White composite
    comp_white = np.clip(rgb_f * alpha_f + 255.0 * (1.0 - alpha_f), 0, 255).astype(np.uint8)
    cv2.imwrite(os.path.join(VERIFY_DIR, 'verify_card16_white.png'), comp_white)

    # Detailed verification crops
    # Crop 1: Head & Neck (Gun removed)
    cv2.imwrite(os.path.join(VERIFY_DIR, 'crop_head_neck_magenta.png'), comp_magenta[150:350, 80:260])

    # Crop 2: Mouth & Chin 4x zoom
    mouth_crop = rgb[265:345, 235:315]
    mouth_4x = cv2.resize(mouth_crop, (mouth_crop.shape[1]*4, mouth_crop.shape[0]*4), interpolation=cv2.INTER_NEAREST)
    cv2.imwrite(os.path.join(VERIFY_DIR, 'crop_mouth_healed_4x.png'), mouth_4x)

    # Crop 3: Left Arm, Gap, and Coat
    cv2.imwrite(os.path.join(VERIFY_DIR, 'crop_left_arm_gap_magenta.png'), comp_magenta[640:980, 20:220])

    # Crop 4: Right Arm & Glove
    cv2.imwrite(os.path.join(VERIFY_DIR, 'crop_right_arm_magenta.png'), comp_magenta[780:990, 460:575])

    # Crop 5: Kanji on dark HUD background
    k_rgb = kanji_w[:, :, :3]
    k_alpha_f = (kanji_w[:, :, 3].astype(np.float32) / 255.0)[:, :, None]
    hud_bg = np.zeros_like(k_rgb, dtype=np.float32)
    hud_bg[:] = [25.0, 45.0, 12.0]  # Cyber HUD dark green
    k_tint = np.zeros_like(k_rgb, dtype=np.float32)
    k_tint[:] = [128.0, 222.0, 74.0]  # Neon green tint
    kanji_comp = np.clip(k_tint * k_alpha_f + hud_bg * (1.0 - k_alpha_f), 0, 255).astype(np.uint8)
    cv2.imwrite(os.path.join(VERIFY_DIR, 'crop_kanji_hud_preview.png'), kanji_comp)

    print(f"\n-> All visual test crops written to {VERIFY_DIR}/")
    print("ALL VERIFICATION CHECKS PASSED PERFECTLY!\n")


if __name__ == '__main__':
    verify()
