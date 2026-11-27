import cv2
import numpy as np
import os

OUT_DIR = 'c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts'
BRAIN = 'C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8'

def verify_all():
    print("================================================================================")
    print("                 VALIDATION SUITE: CARD 11 & CARD 12 CUTOUTS                   ")
    print("================================================================================")
    
    # --- CARD 11 ---
    p11 = os.path.join(OUT_DIR, 'cutout_11.png')
    src11_p = os.path.join(BRAIN, '.user_uploaded', 'media_1792521598080_d0abdee0.png')
    im11 = cv2.imread(p11, cv2.IMREAD_UNCHANGED)
    src11 = cv2.imread(src11_p)
    assert im11 is not None, f"Missing {p11}"
    assert src11 is not None, f"Missing {src11_p}"
    h11, w11, c11 = im11.shape
    assert (w11, h11) == (768, 1024), f"Wrong Card 11 dimensions: {w11}x{h11}"
    
    a11 = im11[:, :, 3]
    bgr11 = im11[:, :, :3]
    g11 = cv2.cvtColor(src11, cv2.COLOR_BGR2GRAY)
    
    solid11 = int(np.sum(a11 == 255))
    edge11 = int(np.sum((a11 > 0) & (a11 < 255)))
    zero11 = int(np.sum(a11 == 0))
    
    print("\n--- CARD 11 (NOIR TWINTAIL) ---")
    print(f"1. Alpha Distribution: Solid={solid11:,} (>200,000 required), Edge={edge11:,}, Transparent={zero11:,}")
    assert solid11 > 200000, f"Solid alpha too low: {solid11}"
    
    # Connected components
    num_cc11, labels11, stats11, _ = cv2.connectedComponentsWithStats((a11 > 20).astype(np.uint8))
    areas11 = stats11[1:, cv2.CC_STAT_AREA]
    largest_idx11 = 1 + np.argmax(areas11)
    main_area11 = stats11[largest_idx11, cv2.CC_STAT_AREA]
    strays11 = [stats11[i, cv2.CC_STAT_AREA] for i in range(1, num_cc11) if i != largest_idx11 and stats11[i, cv2.CC_STAT_AREA] > 100]
    print(f"2. Connected Components: Main subject area={main_area11:,} px, Stray CCs (>100px)={len(strays11)}")
    assert len(strays11) == 0, f"Card 11 stray components: {strays11}"
    
    # User issue 1: Arm-knee white studio triangle (rows 500..750, cols 195..350)
    gap11_wall = (a11[500:750, 195:350] > 0) & (g11[500:750, 195:350] > 110)
    bad_gap11 = int(np.sum(gap11_wall))
    print(f"3. Arm-Knee Gap Cleanliness: Wall pixels remaining={bad_gap11} (Requirement: 0) -> {'PASS' if bad_gap11 == 0 else 'FAIL'}")
    assert bad_gap11 == 0, f"Card 11 arm-knee gap still has {bad_gap11} wall pixels!"
    
    # User issue 2a: Floor wedge under coat hem (rows 850..1000, cols 320..680)
    coat_floor_wedge = (a11[850:1000, 420:680] > 0) & (g11[850:1000, 420:680] > 65)
    bad_wedge = int(np.sum(coat_floor_wedge))
    print(f"4. Coat Hem Floor Wedge: Grey floor pixels remaining under coat={bad_wedge} (Requirement: 0) -> {'PASS' if bad_wedge == 0 else 'FAIL'}")
    assert bad_wedge == 0, f"Card 11 coat floor wedge has {bad_wedge} pixels!"
    
    # User issue 2b: Footwear / Shoe presence (rows 850..995, cols 250..450)
    shoe_px = int(np.sum(a11[850:995, 250:450] > 50))
    shoe_ys, shoe_xs = np.where(a11[850:995, 250:450] > 50)
    print(f"5. Footwear Restoration: Active shoe pixels={shoe_px:,}, Y=[{shoe_ys.min()+850}..{shoe_ys.max()+850}], X=[{shoe_xs.min()+250}..{shoe_xs.max()+250}] -> {'PASS' if shoe_px > 5000 else 'FAIL'}")
    assert shoe_px > 5000, f"Footwear missing or too few pixels: {shoe_px}"
    
    # Floor shadow below row 995
    bottom_noise11 = int(np.sum(a11[995:, :] > 0))
    print(f"6. Bottom Floor Shadow (rows >= 995): Non-zero pixels={bottom_noise11} (Requirement: 0) -> {'PASS' if bottom_noise11 == 0 else 'FAIL'}")
    assert bottom_noise11 == 0, f"Floor shadow present below row 995: {bottom_noise11} px"
    
    # Upper body perimeter defringing
    edge11_px = (a11 >= 15) & (a11 <= 240) & (np.arange(h11)[:, None] < 850)
    bright_upper11 = int(np.sum(np.all(bgr11[edge11_px] > 130, axis=1)))
    print(f"7. Upper Body Edge Halo Check (>130 RGB): {bright_upper11} (Requirement: 0) -> {'PASS' if bright_upper11 == 0 else 'FAIL'}")
    assert bright_upper11 == 0, f"Upper body white halo present: {bright_upper11} px"
    print(">>> CARD 11: 100% VALIDATION PASSED!")
    
    # --- CARD 12 ---
    p12 = os.path.join(OUT_DIR, 'cutout_12.png')
    src12_p = os.path.join(BRAIN, 'glacier_operative_white_bg_1792519666032.jpg')
    im12 = cv2.imread(p12, cv2.IMREAD_UNCHANGED)
    src12 = cv2.imread(src12_p)
    assert im12 is not None, f"Missing {p12}"
    assert src12 is not None, f"Missing {src12_p}"
    h12, w12, c12 = im12.shape
    assert (w12, h12) == (896, 1200), f"Wrong Card 12 dimensions: {w12}x{h12}"
    
    a12 = im12[:, :, 3]
    bgr12 = im12[:, :, :3]
    g12 = cv2.cvtColor(src12, cv2.COLOR_BGR2GRAY)
    
    solid12 = int(np.sum(a12 == 255))
    edge12 = int(np.sum((a12 > 0) & (a12 < 255)))
    zero12 = int(np.sum(a12 == 0))
    
    print("\n--- CARD 12 (GLACIER GODZILLA) ---")
    print(f"1. Alpha Distribution: Solid={solid12:,} (>200,000 required), Edge={edge12:,}, Transparent={zero12:,}")
    assert solid12 > 200000, f"Solid alpha too low: {solid12}"
    
    # Connected components
    num_cc12, labels12, stats12, _ = cv2.connectedComponentsWithStats((a12 > 20).astype(np.uint8))
    areas12 = stats12[1:, cv2.CC_STAT_AREA]
    largest_idx12 = 1 + np.argmax(areas12)
    main_area12 = stats12[largest_idx12, cv2.CC_STAT_AREA]
    strays12 = [stats12[i, cv2.CC_STAT_AREA] for i in range(1, num_cc12) if i != largest_idx12 and stats12[i, cv2.CC_STAT_AREA] > 100]
    print(f"2. Connected Components: Main subject area={main_area12:,} px, Stray CCs (>100px)={len(strays12)}")
    assert len(strays12) == 0, f"Card 12 stray components: {strays12}"
    
    # Outer border cleanliness
    top_noise12 = int(np.sum(a12[:20, :] > 0))
    left_noise12 = int(np.sum(a12[:, :20] > 0))
    right_noise12 = int(np.sum(a12[:, -20:] > 0))
    print(f"3. Outer Borders: Top={top_noise12}, Left={left_noise12}, Right={right_noise12}")
    assert top_noise12 == 0 and left_noise12 == 0 and right_noise12 == 0, "Outer border noise detected!"
    
    # User issue: Space between legs / trench coat flaps (rows 956..1200, cols 380..500)
    leg_gap_white = (a12[956:1200, 380:500] > 50) & (g12[956:1200, 380:500] > 200)
    bad_gap12 = int(np.sum(leg_gap_white))
    print(f"4. Leg Gap Studio Background: Opaque white pixels between legs={bad_gap12} (Requirement: 0) -> {'PASS' if bad_gap12 == 0 else 'FAIL'}")
    assert bad_gap12 == 0, f"Card 12 leg gap has {bad_gap12} white studio pixels!"
    
    # Check that negative space between legs is transparent
    gap_trans = int(np.sum(a12[980:1200, 442:448] == 0))
    expected_trans = 220 * 6
    print(f"5. Negative Space Transparency: Transparent pixels in core leg gap={gap_trans:,}/{expected_trans:,} -> {'PASS' if gap_trans == expected_trans else 'FAIL'}")
    assert gap_trans == expected_trans, f"Leg gap core not fully transparent: {gap_trans} vs {expected_trans}"
    
    # Leg edge defringing
    edge12_px = (a12 >= 15) & (a12 <= 240) & (np.arange(h12)[:, None] >= 950) & (np.arange(w12)[None, :] >= 350) & (np.arange(w12)[None, :] <= 520)
    leg_rgbs = bgr12[edge12_px]
    bright_leg12 = int(np.sum(np.all(leg_rgbs > 150, axis=1)))
    print(f"6. Leg Gap Edge Halo Check (>150 RGB): {bright_leg12} (Requirement: <= 5) -> {'PASS' if bright_leg12 <= 5 else 'FAIL'}")
    assert bright_leg12 <= 5, f"Leg edge white halo present: {bright_leg12} px"
    print(">>> CARD 12: 100% VALIDATION PASSED!")
    
    print("\n================================================================================")
    print("              ALL VALIDATION TESTS PASSED PERFECTLY FOR CARDS 11 & 12!          ")
    print("================================================================================")

if __name__ == '__main__':
    verify_all()
