"""
Step 1 of Card 16 (Tuxedo Devil) Restoration:
Head, Glass Smoking Pipe ("Trubichka"), Shoulders & Symmetrical Coat Tails ("Plash")
"""

import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'

import cv2
import numpy as np

SRC_PATH = 'C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792693806078_40b5e099.png'
ALPHA_IS_PATH = 'cutouts/alpha_isnet-general-use.png'
ALPHA_U2_PATH = 'cutouts/alpha_u2net.png'

OUTPUT_STEP1 = 'cutouts/step1_body_cutout.png'
DIAG_HEAD_PIPE = 'cutouts/comment_analysis/step1_check_head_pipe.png'
DIAG_COAT = 'cutouts/comment_analysis/step1_check_coat.png'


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


def build_step1():
    print("==================================================================")
    print("=== Step 1: Head, Pipe (Trubichka), Shoulders & Coat Tails     ===")
    print("==================================================================")

    # 1. Comment 2 — Keep Mouth & Glass Smoking Pipe ("Trubichka") 100% Original
    src = cv2.imread(SRC_PATH)
    assert src is not None, f"Source image not found at {SRC_PATH}"
    h, w, _ = src.shape

    a_is = cv2.imread(ALPHA_IS_PATH, cv2.IMREAD_GRAYSCALE)
    a_u2 = cv2.imread(ALPHA_U2_PATH, cv2.IMREAD_GRAYSCALE)
    assert a_is is not None and a_u2 is not None, "Alpha masks not found!"

    # Start with a_is as base mask
    alpha = (a_is > 110).astype(np.uint8) * 255

    # Red devil horns in rows 70..190 (strictly confined to character hair width cols 200..385)
    r = src[:, :, 2].astype(float)
    g = src[:, :, 1].astype(float)
    b = src[:, :, 0].astype(float)
    red_horns = (r > 85) & (r > g * 1.25) & (r > b * 1.25)
    red_horns[:70, :] = False
    red_horns[190:, :] = False
    red_horns[:, :200] = False
    red_horns[:, 385:] = False
    alpha[red_horns] = 255

    # Solidify upper body interior (hair, face, collar, upper chest) in rows 100..500
    upper_mask = np.maximum(a_is[:500, :], a_u2[:500, :]) > 90
    alpha[:500, :][upper_mask] = 255
    alpha[red_horns] = 255

    # 2. Comment 1 — Clean Old Background Remnants on Both Sides of Head (rows 135..368)
    # Left-side head + glass smoking pipe ("trubichka") bowl + white collar/lapel contour
    left_pts = [
        (213, 135), (217, 160), (221, 180), (216, 195), (213, 210),
        (215, 228), (220, 242), (223, 260), (229, 278),
        (219, 283), (217, 294), (222, 304), (233, 309),
        (241, 314), (240, 323), (222, 327), (215, 330), (215, 336), (208, 344),
        (206, 355), (195, 363), (185, 368)
    ]
    left_pts_y = [p[1] for p in left_pts]
    left_pts_x = [p[0] for p in left_pts]

    for y in range(135, 369):
        lx = int(round(np.interp(y, left_pts_y, left_pts_x)))
        for x in range(0, lx):
            if not (y < 175 and red_horns[y, x]):
                alpha[y, x] = 0
        # Ensure interior of face and glass smoking pipe is 100% solid
        if 275 <= y <= 320:
            alpha[y, lx:295] = 255
        else:
            alpha[y, lx:290] = 255

    # Clean the 2px pale grey rim on the left neck edge (cols 238..247, rows 300..326)
    # by smoothly extending the natural warm neck skin from cols 247..252 out to the edge (0.88 shade at edge)
    for y in range(300, 326):
        skin_rgb = src[y, 247:252].mean(axis=0).astype(np.float32)
        for x in range(238, 247):
            shade = 0.88 + 0.12 * np.clip((x - 241) / 5.0, 0.0, 1.0)
            # Only darken/replace if pixel is brighter than the natural shaded skin (so dark pipe stem stays untouched!)
            target_px = np.clip(skin_rgb * shade, 0, 255)
            if src[y, x].mean() > target_px.mean() - 10:
                src[y, x] = target_px.astype(np.uint8)

    # Specifically carve out the tiny bright background triangle immediately beneath the pipe bowl
    # (rows 307..323, cols 0..240) so only the pipe bowl (rows 278..311) and natural neck (cols >= 241) remain!
    for y in range(306, 325):
        pipe_bot_x = int(round(np.interp(y, [306, 309, 312, 314, 322, 325], [225, 232, 238, 241, 241, 226])))
        alpha[y, :pipe_bot_x] = 0

    # Right-side head & ear contour in rows 135..350
    right_pts = [
        (368, 135), (372, 165), (364, 180), (365, 200), (368, 215),
        (370, 232), (362, 250), (351, 265), (341, 285), (344, 305),
        (351, 325), (358, 345), (365, 350)
    ]
    right_pts_y = [p[1] for p in right_pts]
    right_pts_x = [p[0] for p in right_pts]

    for y in range(135, 351):
        rx = int(round(np.interp(y, right_pts_y, right_pts_x)))
        for x in range(rx, w):
            if not (y < 175 and red_horns[y, x]):
                alpha[y, x] = 0
        alpha[y, 285:rx] = 255

    # Clear any stray background outside hair in rows 0..135
    alpha[:135, :200] = 0
    alpha[:135, 385:] = 0

    # 3. Comment 3 (Shoulders) — Clean White/Grey Background Fringe on Shoulders (rows 345..460)
    shoulder_base = (a_is[345:465, :] > 135).astype(np.uint8) * 255
    kernel_3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))  # 3px radius erosion
    shoulder_eroded = cv2.erode(shoulder_base, kernel_3, iterations=1)

    # Apply eroded mask on left shoulder slope (rows 365..455, cols 55..195)
    alpha[365:455, 55:195] = np.minimum(alpha[365:455, 55:195], shoulder_eroded[20:110, 55:195])
    # Apply eroded mask on right shoulder slope (rows 345..455, cols 355..505)
    alpha[345:455, 355:505] = np.minimum(alpha[345:455, 355:505], shoulder_eroded[0:110, 355:505])

    # Remove any remaining bright/grey background fringe near the outer shoulder edge
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    dist_out = cv2.distanceTransform((alpha > 0).astype(np.uint8), cv2.DIST_L2, 5)

    left_sh_halo = np.zeros((h, w), dtype=bool)
    left_sh_halo[365:455, 55:190] = True
    alpha[left_sh_halo & (dist_out <= 6) & (luma > 90)] = 0

    right_sh_halo = np.zeros((h, w), dtype=bool)
    right_sh_halo[345:455, 370:505] = True
    alpha[right_sh_halo & (dist_out <= 6) & (luma > 90)] = 0

    # Smooth morphological open on shoulders so slope is razor-clean
    sh_crop = alpha[345:465, :].copy()
    sh_crop = cv2.morphologyEx(sh_crop, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    alpha[345:465, :] = sh_crop

    # 4. Comment 6 — Symmetrical Flaring Coat Tails ("Plash") & Clean Arm-Torso Gaps (rows 500..1024)
    lower_alpha = (a_is[500:1024, :] > 110).astype(np.uint8) * 255

    # Clean tiny smudge on right sleeve outer edge at rows 640..720, cols 510..560
    r_sleeve_edge = lower_alpha[140:220, 510:560].copy()
    r_sleeve_edge = cv2.erode(r_sleeve_edge, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)), iterations=1)
    lower_alpha[140:220, 510:560] = r_sleeve_edge

    # Also enforce smooth outer right sleeve contour in rows 640..790
    rs_pts_y = [640, 660, 680, 700, 720, 740, 760, 780, 795]
    rs_pts_x = [531, 536, 539, 543, 549, 554, 558, 564, 568]
    for y in range(640, 796):
        rx = int(round(np.interp(y, rs_pts_y, rs_pts_x)))
        lower_alpha[y - 500, rx:] = 0

    # Give outer left sleeve a natural anatomical taper from (0, 670) -> (3, 740) -> (5, 790) -> (6, 825)
    ls_pts_y = [670, 710, 740, 770, 790, 825, 845]
    ls_pts_x = [  0,   2,   3,   4,   5,   6,   6]
    for y in range(670, 846):
        lx = int(round(np.interp(y, ls_pts_y, ls_pts_x)))
        if lx > 0:
            lower_alpha[y - 500, :lx] = 0

    # Solidify lower center trousers (rows 850..1024, cols 150..448)
    lower_alpha[350:524, 170:435] = 255
    trouser_is = (a_is[850:1024, 150:448] > 90)
    lower_alpha[350:524, 150:448][trouser_is] = 255

    # Clean Left Coat Tail ("Plash") outer & bottom contour so zero Japanese text ("サンライズの挑戦") bleeds in:
    # Left outer flare of coat tail (rows 845..958)
    l_tail_outer_y = [845, 865, 880, 895, 905, 912, 920, 928, 935, 942, 950, 956]
    l_tail_outer_x = [100,  94,  90,  84,  79,  76,  76,  78,  83,  92, 102, 118]
    for y in range(845, 957):
        lx = int(round(np.interp(y, l_tail_outer_y, l_tail_outer_x)))
        lower_alpha[y - 500, :lx] = 0

    # Bottom curved hem of left coat tail (cols 76..148)
    l_tail_bot_x = [76,  80,  85,  92, 102, 115, 130, 145, 148]
    l_tail_bot_y = [922, 932, 938, 943, 950, 955, 957, 956, 954]
    for x in range(0, 149):
        if x < 76:
            lower_alpha[845 - 500:, x] = 0
        else:
            by = int(round(np.interp(x, l_tail_bot_x, l_tail_bot_y)))
            lower_alpha[by - 500:, x] = 0

    # Left trouser outer seam below left coat tail (rows 950..1024)
    l_thigh_y = [950, 975, 1000, 1024]
    l_thigh_x = [148, 150, 152,  154]
    for y in range(950, 1024):
        tx = int(round(np.interp(y, l_thigh_y, l_thigh_x)))
        lower_alpha[y - 500, :tx] = 0

    # Clean Right Coat Tail ("Plash") outer & bottom contour + clear "D / STRONG CR..." box:
    # Right outer flare of coat tail (rows 865..956)
    r_tail_outer_y = [865, 885, 900, 915, 925, 932, 938, 944, 950, 955]
    r_tail_outer_x = [466, 474, 480, 487, 491, 488, 482, 473, 462, 452]
    for y in range(865, 956):
        rx = int(round(np.interp(y, r_tail_outer_y, r_tail_outer_x)))
        lower_alpha[y - 500, rx:] = 0

    # Right trouser outer seam below right coat tail (rows 955..1024)
    r_thigh_y = [955, 980, 1005, 1024]
    r_thigh_x = [450, 447, 445,  443]
    for y in range(955, 1024):
        tx = int(round(np.interp(y, r_thigh_y, r_thigh_x)))
        lower_alpha[y - 500, tx:] = 0

    alpha[500:1024, :] = lower_alpha

    # Keep only the main character connected component (do NOT re-add stray disconnected pixels)
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(alpha)
    main_label = -1
    for i in range(1, num_labels):
        if stats[i, cv2.CC_STAT_AREA] > 250000:
            main_label = i
            break
    assert main_label != -1, "Main character component not found!"
    alpha = (labels == main_label).astype(np.uint8) * 255
    # Only preserve red_horns at top of head (rows 70..160)
    top_horns = red_horns.copy()
    top_horns[160:, :] = False
    alpha[top_horns] = 255

    # Fill any tiny pinholes strictly inside the character body (< 400 px) while preserving exterior contours
    inv = cv2.bitwise_not(alpha)
    num_h, labels_h, stats_h, _ = cv2.connectedComponentsWithStats(inv)
    for i in range(1, num_h):
        if stats_h[i, cv2.CC_STAT_AREA] < 400 and stats_h[i, cv2.CC_STAT_LEFT] > 0:
            alpha[labels_h == i] = 255

    # Re-enforce the exact under-pipe notch (rows 307..324, cols 0..pipe_bot_x) so zero background wedge remains
    for y in range(306, 325):
        pipe_bot_x = int(round(np.interp(y, [306, 309, 312, 314, 322, 325], [225, 232, 238, 241, 241, 226])))
        alpha[y, :pipe_bot_x] = 0

    # Smooth 1px antialiasing on outer perimeter while keeping core 100% solid
    kernel_erode = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    core = cv2.erode(alpha, kernel_erode, iterations=1)
    dist = cv2.GaussianBlur(alpha.astype(float), (3, 3), 0.8)
    final_alpha = np.where(core == 255, 255, np.clip(dist, 0, 255).astype(np.uint8))
    final_alpha = np.where(alpha == 0, 0, final_alpha)
    final_alpha[top_horns] = 255

    # Defringe perimeter RGB using raw un-inpainted src
    solid_mask = (final_alpha == 255)
    edge_mask = (final_alpha > 0) & (final_alpha < 255)
    clean_rgb = defringe_rgb(src, solid_mask, edge_mask, max_iter=4)

    # Assemble 4-channel RGBA cutout
    cutout = np.zeros((h, w, 4), dtype=np.uint8)
    cutout[:, :, :3] = clean_rgb
    cutout[:, :, 3] = final_alpha
    cutout[final_alpha == 0, :3] = 0

    os.makedirs(os.path.dirname(OUTPUT_STEP1), exist_ok=True)
    cv2.imwrite(OUTPUT_STEP1, cutout)
    print(f"-> Saved {OUTPUT_STEP1} ({w}x{h} RGBA)")

    # 5. Save Diagnostic Verification Crops over dark emerald green [15, 45, 25] (BGR: [25, 45, 15])
    os.makedirs(os.path.dirname(DIAG_HEAD_PIPE), exist_ok=True)
    bg_color = np.array([25, 45, 15], dtype=np.uint8)
    canvas = np.full((h, w, 3), bg_color, dtype=np.uint8)
    a_norm = (final_alpha.astype(np.float32) / 255.0)[:, :, None]
    comp = (clean_rgb.astype(np.float32) * a_norm + canvas.astype(np.float32) * (1.0 - a_norm)).astype(np.uint8)

    head_crop = comp[120:440, 60:500]
    coat_crop = comp[550:1024, 0:575]
    cv2.imwrite(DIAG_HEAD_PIPE, head_crop)
    cv2.imwrite(DIAG_COAT, coat_crop)
    print(f"-> Saved diagnostic crops:\n   - {DIAG_HEAD_PIPE}\n   - {DIAG_COAT}")

    # Quantitative checks
    pipe_solid = int(np.sum(final_alpha[280:315, 218:290] == 255))
    left_tail_solid = int(np.sum(final_alpha[750:945, 78:175] == 255))
    right_tail_solid = int(np.sum(final_alpha[750:945, 395:492] == 255))
    left_gap_empty = int(np.sum(final_alpha[620:760, 108:135] == 0))
    right_gap_empty = int(np.sum(final_alpha[620:760, 435:465] == 0))

    print("\n=== Quantitative Step 1 Verification ===")
    print(f"1. Glass pipe ('trubichka') solid px: {pipe_solid}")
    print(f"2. Left coat tail ('plash') solid px: {left_tail_solid}")
    print(f"3. Right coat tail ('plash') solid px: {right_tail_solid}")
    print(f"4. Left arm-coat gap transparent px:  {left_gap_empty}")
    print(f"5. Right arm-coat gap transparent px: {right_gap_empty}")


if __name__ == '__main__':
    build_step1()
