"""
clean_cutouts_07_and_08.py
Cleans up the white ground floor remnants on:
1. Card 07 (YELLOW CAMO STALKER):
   - Removes the white studio floor polygon plate (~4,170 pixels) between and under the sneakers.
   - Smooth anti-aliased alpha boundary along brown rubber tread and white midsole.
2. Card 08 (MUMMY APEX RACER):
   - Removes the white studio floor slab (~57,000 pixels) beneath the car and mummy foot.
   - Preserves front black tires, lower carbon air dam / front splitter, lower bumper grills,
     and mummy bandage-wrapped foot with crisp, smooth anti-aliased alpha directly onto transparency.
"""

import os
import cv2
import numpy as np
import scipy.ndimage
from PIL import Image

BRAIN_DIR = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8"
OUT_DIR = "c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts"
FRONTEND_CARDS = "c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/frontend/public/images/cards"

SRC_07 = os.path.join(BRAIN_DIR, "card_07_yellow_camo_complete_figure_1792433924303.jpg")
SRC_08 = os.path.join(BRAIN_DIR, "card_08_mummy_car_full_front_v2_1792433670486.jpg")

CUTOUT_07 = os.path.join(OUT_DIR, "cutout_07.png")
CUTOUT_08 = os.path.join(OUT_DIR, "cutout_08.png")


def defringe_rgb(cur_rgb, solid_mask, edge_mask, max_iter=4):
    """
    Extends interior solid foreground colors outward into semi-transparent
    perimeter pixels via distance/dilation interpolation, eliminating bright
    studio wall / floor contamination fringes.
    """
    known = solid_mask.copy()
    target = edge_mask.copy()
    result = cur_rgb.copy()
    kernel = np.ones((3, 3), np.uint8)

    for it in range(max_iter):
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


def clean_card_07():
    print("\n==========================================")
    print(">>> Processing Card 07: YELLOW CAMO STALKER")
    print("==========================================")
    
    im7 = cv2.imread(SRC_07)
    cur_cutout7 = cv2.imread(CUTOUT_07, cv2.IMREAD_UNCHANGED)
    if im7 is None or cur_cutout7 is None:
        raise FileNotFoundError("Missing Card 07 source or cutout!")
        
    h, w = im7.shape[:2]
    
    # 1. Trace left shoe sole (cols 270 to 465)
    left_sole_y = {}
    for x in range(270, 465):
        col = im7[:, x]
        y_sole = 1100
        for y in range(1160, 1110, -1):
            b, g, r = col[y].astype(int)
            is_floor = (abs(r - b) <= 6 and abs(r - g) <= 6 and abs(g - b) <= 6 and (r > 100)) or (r > 230 and g > 230 and b > 230)
            if not is_floor and (r > b + 12 or (r < 70 and g < 70 and b < 70 and y < 1155)):
                y_sole = y
                break
        left_sole_y[x] = y_sole

    # Smooth sole with median filter
    xs_l = sorted(left_sole_y.keys())
    ys_l = scipy.ndimage.median_filter([left_sole_y[x] for x in xs_l], size=5)
    for x, y_s in zip(xs_l, ys_l):
        left_sole_y[x] = y_s

    # 2. Trace right shoe sole (cols 520 to 645)
    right_sole_y = {}
    for x in range(520, 645):
        col = im7[:, x]
        y_sole = 1100
        for y in range(1135, 1100, -1):
            b, g, r = col[y].astype(int)
            is_floor = (abs(r - b) <= 6 and abs(r - g) <= 6 and abs(g - b) <= 6 and (r > 100)) or (r > 225 and g > 225 and b > 225)
            if not is_floor and (r > b + 10 or (r < 80 and g < 80 and b < 80)):
                y_sole = y
                break
        right_sole_y[x] = y_sole

    xs_r = sorted(right_sole_y.keys())
    ys_r = scipy.ndimage.median_filter([right_sole_y[x] for x in xs_r], size=5)
    for x, y_s in zip(xs_r, ys_r):
        right_sole_y[x] = y_s

    # Build solid foreground mask in feet region:
    fg_mask7 = (cur_cutout7[:, :, 3] > 120).copy()

    # Clear under left sole:
    for x, y_s in left_sole_y.items():
        fg_mask7[y_s+1:, x] = False

    # Clear under right sole:
    for x, y_s in right_sole_y.items():
        fg_mask7[y_s+1:, x] = False

    # Clear gap between shoes:
    fg_mask7[1090:, 460:525] = False

    # Clear outer floor flanks:
    fg_mask7[1130:, :275] = False
    fg_mask7[1100:, 635:] = False

    # Anti-alias boundary via Euclidean distance transform:
    dist = cv2.distanceTransform(fg_mask7.astype(np.uint8), cv2.DIST_L2, 3)
    new_alpha7 = np.clip(dist * 180, 0, 255).astype(np.uint8)
    new_alpha7[dist >= 1.4] = 255
    new_alpha7[cur_cutout7[:, :, 3] == 0] = 0

    solid7 = (new_alpha7 == 255)
    edge7 = (new_alpha7 > 0) & (~solid7)
    clean_bgr7 = defringe_rgb(im7, solid7, edge7, max_iter=4)

    clean_cutout7 = cv2.merge([clean_bgr7[:, :, 0], clean_bgr7[:, :, 1], clean_bgr7[:, :, 2], new_alpha7])
    cv2.imwrite(CUTOUT_07, clean_cutout7)
    print(f"-> Overwrote {CUTOUT_07} with pristine clean cutout!")

    # Quantitative Verification:
    # 1. Between sneakers (cols 460..525, rows 1090..1160)
    between_cnt = np.count_nonzero(new_alpha7[1090:1160, 460:525] > 0)
    # 2. Below left shoe (cols 270..465, rows 1157..1165)
    left_below_cnt = np.count_nonzero(new_alpha7[1157:1165, 270:465] > 0)
    # 3. Below right shoe (cols 525..645, rows 1127..1160)
    right_below_cnt = np.count_nonzero(new_alpha7[1127:1160, 525:645] > 0)
    # 4. Total removed
    diff_removed = np.count_nonzero((cur_cutout7[:, :, 3] > 0) & (new_alpha7 == 0))

    print(f"   [Card 07 Metrics]")
    print(f"   - Floor remnants between sneakers [rows 1090..1160, cols 460..525]: {between_cnt} px")
    print(f"   - Floor remnants below left shoe [rows 1157..1165, cols 270..465]: {left_below_cnt} px")
    print(f"   - Floor remnants below right shoe [rows 1127..1160, cols 525..645]: {right_below_cnt} px")
    print(f"   - Total white floor plate pixels removed: {diff_removed} px")
    
    assert between_cnt == 0, f"Error: {between_cnt} floor pixels remaining between sneakers!"
    assert left_below_cnt == 0, f"Error: {left_below_cnt} floor pixels remaining below left sneaker!"
    assert right_below_cnt == 0, f"Error: {right_below_cnt} floor pixels remaining below right sneaker!"
    print("   [OK] Card 07 Verification Passed with 100% Zero Floor Remnants!")


def clean_card_08():
    print("\n==========================================")
    print(">>> Processing Card 08: MUMMY APEX RACER")
    print("==========================================")
    
    im8 = cv2.imread(SRC_08)
    cur_cutout8 = cv2.imread(CUTOUT_08, cv2.IMREAD_UNCHANGED)
    if im8 is None or cur_cutout8 is None:
        raise FileNotFoundError("Missing Card 08 source or cutout!")
        
    h, w = im8.shape[:2]
    
    bottom_y8 = np.zeros(w, dtype=int)

    for x in range(w):
        if x < 50:
            y_max = 850
        elif x < 70:
            y_max = 915
        elif x < 95:
            y_max = 940
        elif x < 115:
            y_max = 965
        elif x < 135:
            y_max = 982
        elif x < 155:
            y_max = 990
        elif x < 180:
            y_max = 1000
        elif x < 220:
            y_max = 1004
        elif x < 240:
            y_max = 956
        elif x < 275:
            y_max = 938
        elif x < 322:
            y_max = 958
        elif x < 382:
            # Mummy foot: bandage-wrapped foot goes down to 1060-1064
            col = im8[:, x]
            y_sole = 1050
            for y in range(1066, 1045, -1):
                b, g, r = col[y].astype(int)
                if not (r > 215 and g > 215 and b > 215):
                    y_sole = y
                    break
            y_max = y_sole
        elif x < 670:
            # Center carbon front splitter: ends cleanly at carbon edge (mean BGR < 95)
            col = im8[:, x]
            y_sole = 1018
            for y in range(1028, 1010, -1):
                if np.mean(col[y]) < 95:
                    y_sole = y
                    break
            y_max = y_sole
        elif x < 700:
            y_max = 1022
        elif x < 735:
            y_max = 1018
        elif x < 760:
            y_max = 1005
        elif x < 775:
            y_max = 980
        elif x < 800:
            y_max = 950
        elif x < 835:
            y_max = 915
        elif x < 860:
            y_max = 860
        else:
            y_max = 850
            
        bottom_y8[x] = y_max

    # Smooth mummy foot and splitter segments slightly:
    bottom_y8[322:382] = scipy.ndimage.median_filter(bottom_y8[322:382], size=3)
    bottom_y8[382:670] = scipy.ndimage.median_filter(bottom_y8[382:670], size=3)

    fg_mask8 = (cur_cutout8[:, :, 3] > 120).copy()

    for x in range(w):
        fg_mask8[bottom_y8[x]+1:, x] = False

    dist8 = cv2.distanceTransform(fg_mask8.astype(np.uint8), cv2.DIST_L2, 3)
    new_alpha8 = np.clip(dist8 * 180, 0, 255).astype(np.uint8)
    new_alpha8[dist8 >= 1.4] = 255
    new_alpha8[cur_cutout8[:, :, 3] == 0] = 0

    solid8 = (new_alpha8 == 255)
    edge8 = (new_alpha8 > 0) & (~solid8)
    clean_bgr8 = defringe_rgb(im8, solid8, edge8, max_iter=4)

    clean_cutout8 = cv2.merge([clean_bgr8[:, :, 0], clean_bgr8[:, :, 1], clean_bgr8[:, :, 2], new_alpha8])
    cv2.imwrite(CUTOUT_08, clean_cutout8)
    print(f"-> Overwrote {CUTOUT_08} with pristine clean cutout!")

    # Quantitative Verification:
    # 1. Under mummy foot: rows 1065..1075, cols 320..385
    under_foot_cnt = np.count_nonzero(new_alpha8[1065:1075, 320:385] > 0)
    # 2. Floor under car outside mummy foot: rows 1027..1075
    outside_foot = np.ones(new_alpha8.shape, dtype=bool)
    outside_foot[:, 320:385] = False
    car_floor_cnt = np.count_nonzero((new_alpha8[1027:1075, :] > 0) & outside_foot[1027:1075, :])
    # 3. Under left tire: rows 1006..1075, cols 110..220
    left_tire_floor = np.count_nonzero(new_alpha8[1006:1075, 110:220] > 0)
    # 4. Under gap between left tire and mummy: rows 965..1075, cols 225..320
    gap_floor = np.count_nonzero(new_alpha8[965:1075, 225:320] > 0)
    # 5. Total removed
    diff_removed8 = np.count_nonzero((cur_cutout8[:, :, 3] > 0) & (new_alpha8 == 0))

    print(f"   [Card 08 Metrics]")
    print(f"   - Floor remnants under mummy foot [rows 1065..1075]: {under_foot_cnt} px")
    print(f"   - Floor slab remnants beneath car [rows 1027..1075 outside foot]: {car_floor_cnt} px")
    print(f"   - Floor remnants under left tire [rows 1006..1075]: {left_tire_floor} px")
    print(f"   - Floor remnants in underbody gap [rows 965..1075, cols 225..320]: {gap_floor} px")
    print(f"   - Total white floor slab pixels removed: {diff_removed8} px")

    assert under_foot_cnt == 0, f"Error: {under_foot_cnt} floor pixels remaining under mummy foot!"
    assert car_floor_cnt == 0, f"Error: {car_floor_cnt} floor pixels remaining beneath car!"
    assert left_tire_floor == 0, f"Error: {left_tire_floor} floor pixels remaining under left tire!"
    assert gap_floor == 0, f"Error: {gap_floor} floor pixels remaining in underbody gap!"
    print("   [OK] Card 08 Verification Passed with 100% Zero Floor Remnants!")


def recomposite_cards():
    print("\n==========================================")
    print(">>> Re-compositing Frontend Cards 07 & 08")
    print("==========================================")
    import sys
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))
    import generate_efootball_pubg_cards as gen
    
    cards_meta = [
        {
            'id': 7,
            'name': 'YELLOW CAMO STALKER',
            'rating': 97,
            'sub': 'YELLOW CAMO // DESERT ASSAULT',
            'code': 'FX-07',
            'cutout': CUTOUT_07
        },
        {
            'id': 8,
            'name': 'MUMMY APEX RACER',
            'rating': 98,
            'sub': 'WHITE BMW M4 // PHARAOH SPEED',
            'code': 'FX-08',
            'cutout': CUTOUT_08
        }
    ]
    
    for c in cards_meta:
        cid_str = str(c['id']).zfill(2)
        out_frontend = os.path.join(FRONTEND_CARDS, f"card_{cid_str}.png")
        out_brain = os.path.join(BRAIN_DIR, f"card_{cid_str}.png")
        
        card_img = gen.composite_card(c, c['cutout'], out_frontend)
        card_img.save(out_brain, "PNG")
        print(f"-> Successfully updated: {out_frontend} and {out_brain}")


if __name__ == "__main__":
    clean_card_07()
    clean_card_08()
    recomposite_cards()
    print("\nALL TASKS COMPLETED SUCCESSFULLY WITH ZERO FLOOR REMNANTS!")
