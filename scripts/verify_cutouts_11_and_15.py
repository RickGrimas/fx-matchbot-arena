import cv2
import numpy as np
import os

OUT_DIR = 'c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts'

def verify_cutout(card_id, filename, expected_size):
    path = os.path.join(OUT_DIR, filename)
    print(f"\n================ VALIDATION FOR CARD {card_id} ({filename}) ================")
    if not os.path.exists(path):
        raise FileNotFoundError(f"Missing file: {path}")
        
    im = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    assert im is not None, f"Could not read {path}"
    assert len(im.shape) == 3 and im.shape[2] == 4, f"Not RGBA format: {im.shape}"
    h, w, c = im.shape
    assert (w, h) == expected_size, f"Incorrect dimensions: {(w, h)} vs expected {expected_size}"
    
    alpha = im[:, :, 3]
    bgr = im[:, :, :3]
    
    # 1. Solid Alpha Count (> 200,000)
    solid_count = int(np.sum(alpha == 255))
    edge_count = int(np.sum((alpha > 0) & (alpha < 255)))
    zero_count = int(np.sum(alpha == 0))
    print(f"1. Alpha Distribution:")
    print(f"   - Solid (alpha == 255): {solid_count:,} (Requirement: > 200,000) -> {'PASS' if solid_count > 200000 else 'FAIL'}")
    print(f"   - Edge (0 < alpha < 255): {edge_count:,}")
    print(f"   - Transparent (alpha == 0): {zero_count:,}")
    assert solid_count > 200000, f"Solid alpha count too low: {solid_count}"
    
    # 2. Stray Connected Components (> 100 px)
    num_cc, labels, stats, centroids = cv2.connectedComponentsWithStats((alpha > 20).astype(np.uint8))
    stray_components = []
    main_area = 0
    if num_cc > 1:
        # sorted by area
        areas = stats[1:, cv2.CC_STAT_AREA]
        largest_idx = 1 + np.argmax(areas)
        main_area = stats[largest_idx, cv2.CC_STAT_AREA]
        for idx in range(1, num_cc):
            if idx != largest_idx and stats[idx, cv2.CC_STAT_AREA] > 100:
                stray_components.append((idx, stats[idx, cv2.CC_STAT_AREA]))
                
    print(f"2. Connected Components Check:")
    print(f"   - Total foreground components: {num_cc - 1}")
    print(f"   - Main subject area: {main_area:,} px")
    print(f"   - Stray background components > 100 px: {len(stray_components)} -> {'PASS' if len(stray_components) == 0 else 'FAIL'}")
    assert len(stray_components) == 0, f"Found stray components > 100 px: {stray_components}"
    
    # 3. White / Light Edge Halo Check
    # Examine perimeter pixels (alpha in [15, 240])
    edge_pixels = (alpha >= 15) & (alpha <= 240)
    edge_bgr = bgr[edge_pixels]
    edge_alphas = alpha[edge_pixels]
    
    # A white halo pixel is an edge pixel with studio wall grey/white contamination:
    # high brightness (R,G,B > 140) and very low saturation (grey/white) that does NOT belong to the character
    if card_id == 11:
        # In Card 11, the only white part is her heels/socks at rows > 850
        # Upper body (hair, head, blazer, face) at rows < 850 must have zero white/grey studio wall halo!
        upper_edge = edge_pixels & (np.tile(np.arange(h)[:, None] < 850, (1, w)))
        upper_rgbs = bgr[upper_edge]
        bright_upper = np.sum((upper_rgbs[:, 0] > 130) & (upper_rgbs[:, 1] > 130) & (upper_rgbs[:, 2] > 130))
        print(f"3. Edge Halo & Wall Contamination Check:")
        print(f"   - Upper body perimeter pixels: {np.sum(upper_edge):,}")
        print(f"   - Upper body perimeter mean RGB: {upper_rgbs.mean(axis=0).round(1).tolist()}")
        print(f"   - Upper body white/grey halo pixels (>130 RGB): {bright_upper} -> {'PASS' if bright_upper == 0 else 'FAIL'}")
        assert bright_upper == 0, f"Found {bright_upper} bright edge pixels in Card 11 upper body!"
        
        # Specific: row >= 998 must be clean zero
        bottom_noise = np.sum(alpha[998:, :] > 0)
        print(f"4. Card 11 Specific - Bottom Heels & Floor Shadow (rows >= 998):")
        print(f"   - Pixels with alpha > 0 below row 998: {bottom_noise} -> {'PASS' if bottom_noise == 0 else 'FAIL'}")
        assert bottom_noise == 0, f"Floor shadow present below row 998: {bottom_noise} px"
        
        # Specific: hair right wall fragments (y in [180, 360], x > 495)
        right_hair_noise = np.sum(alpha[180:360, 495:] > 0)
        print(f"5. Card 11 Specific - Right Hair Wall Fragments (y 180-360, x >= 495):")
        print(f"   - Wall fragment pixels to right of hair: {right_hair_noise} -> {'PASS' if right_hair_noise == 0 else 'FAIL'}")
        assert right_hair_noise == 0, f"Wall fragments present right of hair: {right_hair_noise} px"
        
    elif card_id == 15:
        # In Card 15, operative is in dark leather jacket, red horns, black shirt, dragon M416
        # Edge pixels on black/dark background:
        # Check borders
        left_noise = np.sum(alpha[:, :20] > 0)
        top_noise = np.sum(alpha[:100, :] > 0)
        right_noise = np.sum(alpha[:680, 560:] > 0)
        print(f"3. Border Alpha Cleanliness:")
        print(f"   - Left border (cols 0-20) non-zero: {left_noise} -> {'PASS' if left_noise == 0 else 'FAIL'}")
        print(f"   - Top border (rows 0-100) non-zero: {top_noise} -> {'PASS' if top_noise == 0 else 'FAIL'}")
        print(f"   - Right border (cols 560-576 above row 680) non-zero: {right_noise} -> {'PASS' if right_noise == 0 else 'FAIL'}")
        assert left_noise == 0 and top_noise == 0 and right_noise == 0, "Border noise detected!"
        
        # Upper body edge halo check (rows 100-380: horns and face)
        horns_face_edge = edge_pixels & (np.tile((np.arange(h)[:, None] >= 100) & (np.arange(h)[:, None] <= 380), (1, w)))
        hf_rgbs = bgr[horns_face_edge]
        bright_hf = np.sum((hf_rgbs[:, 0] > 130) & (hf_rgbs[:, 1] > 130) & (hf_rgbs[:, 2] > 130))
        print(f"4. Edge Halo & Wall Contamination Check:")
        print(f"   - Horns & Face perimeter pixels: {np.sum(horns_face_edge):,}")
        print(f"   - Horns & Face perimeter mean RGB: {hf_rgbs.mean(axis=0).round(1).tolist()}")
        print(f"   - Horns & Face bright halo pixels (>130 RGB): {bright_hf} -> {'PASS' if bright_hf == 0 else 'FAIL'}")
        assert bright_hf == 0, f"Found {bright_hf} bright edge pixels around horns/face!"
        
        # Check chest, gun, waist solidness
        chest_holes = np.sum(alpha[400:460, 200:350] < 255)
        gun_holes = np.sum(alpha[530:630, 100:420] < 255)
        waist_holes = np.sum(alpha[800:1000, 150:380] < 255)
        print(f"5. Core Interior Solidity:")
        print(f"   - Chest core holes (<255): {chest_holes} -> {'PASS' if chest_holes == 0 else 'FAIL'}")
        print(f"   - Gun core holes (<255): {gun_holes} -> {'PASS' if gun_holes == 0 else 'FAIL'}")
        print(f"   - Waist/pants core holes (<255): {waist_holes} -> {'PASS' if waist_holes == 0 else 'FAIL'}")
        assert chest_holes == 0 and gun_holes == 0 and waist_holes == 0, "Internal holes detected!"
        
    print(f"===> CARD {card_id} FULLY VERIFIED: ALL CRITERIA PASSED! <===")

if __name__ == '__main__':
    verify_cutout(11, 'cutout_11.png', (768, 1024))
    verify_cutout(15, 'cutout_15.png', (576, 1024))
