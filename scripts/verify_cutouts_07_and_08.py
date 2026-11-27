"""
verify_cutouts_07_and_08.py
Verifies that white ground floor remnants under Card 07 sneakers and Card 08 BMW M4 / mummy foot
have been reduced to exactly 0.
"""

import os
import cv2
import numpy as np

CUTOUT_07 = "c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts/cutout_07.png"
CUTOUT_08 = "c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts/cutout_08.png"

def verify():
    print("==================================================")
    print("QUANTITATIVE VERIFICATION: CUTOUT 07 & CUTOUT 08")
    print("==================================================")
    
    # ---------------- CARD 07 ----------------
    cut7 = cv2.imread(CUTOUT_07, cv2.IMREAD_UNCHANGED)
    assert cut7 is not None, "Cutout 07 missing!"
    h7, w7, c7 = cut7.shape
    alpha7 = cut7[:, :, 3]
    
    # 1. Check between sneakers: cols 460..525, rows 1090..1160
    between_shoes = alpha7[1090:1160, 460:525]
    between_count = np.count_nonzero(between_shoes > 0)
    
    # 2. Check below left sneaker sole: cols 270..465, rows 1157..1165
    below_left = alpha7[1157:1165, 270:465]
    below_left_count = np.count_nonzero(below_left > 0)
    
    # 3. Check below right sneaker sole: cols 525..645, rows 1127..1160
    below_right = alpha7[1127:1160, 525:645]
    below_right_count = np.count_nonzero(below_right > 0)
    
    # 4. Check for any white floor pixels (R,G,B > 200 with low saturation) under feet
    b7, g7, r7 = cut7[:, :, 0], cut7[:, :, 1], cut7[:, :, 2]
    neutral_white_7 = (r7 > 190) & (g7 > 190) & (b7 > 190) & (np.abs(r7.astype(int) - b7.astype(int)) < 6)
    floor_plate_7 = neutral_white_7 & (alpha7 > 0)
    floor_under_feet_7 = np.count_nonzero(floor_plate_7[1090:1165, 270:645])
    
    print("\n--- Card 07 (YELLOW CAMO STALKER) ---")
    print(f"Dimensions: {w7}x{h7} (RGBA)")
    print(f"White floor plate pixels between sneakers [cols 460-525, rows 1090-1160]: {between_count}")
    print(f"White floor pixels below left sneaker [cols 270-465, rows 1157-1165]:    {below_left_count}")
    print(f"White floor pixels below right sneaker [cols 525-645, rows 1127-1160]:  {below_right_count}")
    print(f"Neutral white studio floor pixels in sole contact zone [rows 1090-1165]: {floor_under_feet_7}")
    
    assert between_count == 0, f"FAILED: {between_count} pixels between sneakers!"
    assert below_left_count == 0, f"FAILED: {below_left_count} pixels below left sneaker!"
    assert below_right_count == 0, f"FAILED: {below_right_count} pixels below right sneaker!"
    assert floor_under_feet_7 == 0, f"FAILED: {floor_under_feet_7} floor pixels in sole contact zone!"
    print("STATUS: PASS (100% Floor Removed, Sneaker Sole Terminations Clean)")

    # ---------------- CARD 08 ----------------
    cut8 = cv2.imread(CUTOUT_08, cv2.IMREAD_UNCHANGED)
    assert cut8 is not None, "Cutout 08 missing!"
    h8, w8, c8 = cut8.shape
    alpha8 = cut8[:, :, 3]
    
    # 1. Check under mummy foot: rows 1065..1075, cols 320..385
    under_mummy_foot = alpha8[1065:1075, 320:385]
    under_mummy_foot_count = np.count_nonzero(under_mummy_foot > 0)
    
    # 2. Check floor slab beneath car outside mummy foot: rows 1027..1075
    outside_foot = np.ones(alpha8.shape, dtype=bool)
    outside_foot[:, 320:385] = False
    car_floor_slab = np.count_nonzero((alpha8[1027:1075, :] > 0) & outside_foot[1027:1075, :])
    
    # 3. Check under left tire: rows 1006..1075, cols 110..220
    under_left_tire = np.count_nonzero(alpha8[1006:1075, 110:220] > 0)
    
    # 4. Check in underbody gap between left tire and mummy: rows 965..1075, cols 225..320
    gap_floor = np.count_nonzero(alpha8[965:1075, 225:320] > 0)

    # 5. Check under right tire: rows 1023..1075, cols 670..770
    under_right_tire = np.count_nonzero(alpha8[1023:1075, 670:770] > 0)
    
    print("\n--- Card 08 (MUMMY APEX RACER) ---")
    print(f"Dimensions: {w8}x{h8} (RGBA)")
    print(f"White floor slab beneath car [rows 1027-1075, outside foot]:       {car_floor_slab}")
    print(f"White floor beneath mummy foot [rows 1065-1075, cols 320-385]:     {under_mummy_foot_count}")
    print(f"White floor beneath left tire [rows 1006-1075, cols 110-220]:       {under_left_tire}")
    print(f"White floor beneath right tire [rows 1023-1075, cols 670-770]:      {under_right_tire}")
    print(f"White floor in underbody gap [rows 965-1075, cols 225-320]:         {gap_floor}")
    
    assert car_floor_slab == 0, f"FAILED: {car_floor_slab} floor slab pixels remaining!"
    assert under_mummy_foot_count == 0, f"FAILED: {under_mummy_foot_count} pixels under foot!"
    assert under_left_tire == 0, f"FAILED: {under_left_tire} pixels under left tire!"
    assert under_right_tire == 0, f"FAILED: {under_right_tire} pixels under right tire!"
    assert gap_floor == 0, f"FAILED: {gap_floor} pixels in underbody gap!"
    print("STATUS: PASS (100% Studio Floor Slab Removed, Car & Mummy Terminate Directly Onto Transparency)")

    print("\n==================================================")
    print("ALL VERIFICATION CHECKS PASSED: 0 WHITE FLOOR PIXELS")
    print("==================================================")

if __name__ == "__main__":
    verify()
