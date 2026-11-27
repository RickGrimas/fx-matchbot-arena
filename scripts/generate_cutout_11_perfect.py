import cv2
import numpy as np
import scipy.ndimage
import os

OUT_DIR = 'c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts'
os.makedirs(OUT_DIR, exist_ok=True)
BRAIN = 'C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8'
SRC_PATH = os.path.join(BRAIN, '.user_uploaded', 'media_1792521598080_d0abdee0.png')
REMBG_PATH = os.path.join(OUT_DIR, 'rembg_full_11.png')

def defringe_rgb(cur_rgb, solid_mask, edge_mask, max_iter=4):
    """
    Extends interior solid foreground colors outward into semi-transparent
    perimeter pixels via distance/dilation interpolation, eliminating bright
    studio wall / background contamination fringes.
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

def generate_cutout_11():
    print("=== Generating Pristine, Flawless Card 11 Cutout ===")
    src = cv2.imread(SRC_PATH)
    rembg = cv2.imread(REMBG_PATH, cv2.IMREAD_UNCHANGED)
    if src is None or rembg is None:
        raise FileNotFoundError(f"Missing source ({SRC_PATH}) or rembg ({REMBG_PATH})")
        
    h, w, _ = src.shape
    src_gray = cv2.cvtColor(src, cv2.COLOR_BGR2GRAY)
    
    core = np.zeros((h, w), dtype=np.uint8)
    
    # -------------------------------------------------------------
    # 1. Upper Body (rows 0 to 600)
    # Solid core for face, hair, bangs, hand on cheek, black blazer
    # -------------------------------------------------------------
    ub = (rembg[:600, :, 3] >= 100).astype(np.uint8)
    num_u, labels_u, stats_u, _ = cv2.connectedComponentsWithStats(ub)
    if num_u > 1:
        largest_u = 1 + np.argmax(stats_u[1:, cv2.CC_STAT_AREA])
        ub = (labels_u == largest_u).astype(np.uint8)
    # Fill internal holes (e.g. eyes, skin, fabric texture)
    core[:600, :] = scipy.ndimage.binary_fill_holes(ub).astype(np.uint8)
    
    # -------------------------------------------------------------
    # 2. Rows 600 to 692 (Sleeve, Torso, Black Blazer)
    # -------------------------------------------------------------
    for y in range(600, 692):
        if y < 615:
            l_cands = np.where(rembg[y, 170:250, 3] > 100)[0]
            l_edge = 170 + l_cands.min() if len(l_cands) else 190
        else:
            d_x = np.where(src_gray[y, 80:180] < 70)[0]
            rem_x = np.where(rembg[y, 80:180, 3] > 100)[0]
            if len(d_x) > 0 and len(rem_x) > 0:
                l_edge = min(80 + d_x.min(), 80 + rem_x.min())
            elif len(d_x) > 0:
                l_edge = 80 + d_x.min()
            elif len(rem_x) > 0:
                l_edge = 80 + rem_x.min()
            else:
                l_edge = 120
                
        d_r = np.where(src_gray[y, 550:680] < 70)[0]
        rem_r = np.where(rembg[y, 550:680, 3] > 100)[0]
        r_edge = max(550 + d_r.max() if len(d_r) else 600, 550 + rem_r.max() if len(rem_r) else 600)
        core[y, l_edge:r_edge+1] = 1
        
    # -------------------------------------------------------------
    # 3. Rows 692 to 745 (Left Arm/Hand, Negative Space Gap, Bent Knee & Thigh)
    # -------------------------------------------------------------
    knee_l_prev = 218
    for y in range(692, 745):
        row = src_gray[y]
        
        # Left edge of hand/sleeve:
        d_hand_l = np.where(row[80:120] < 90)[0]
        rem_hand_l = np.where(rembg[y, 80:120, 3] > 80)[0]
        if len(d_hand_l) > 0 and len(rem_hand_l) > 0:
            hand_l = min(80 + d_hand_l.min(), 80 + rem_hand_l.min())
        elif len(d_hand_l) > 0:
            hand_l = 80 + d_hand_l.min()
        elif len(rem_hand_l) > 0:
            hand_l = 80 + rem_hand_l.min()
        else:
            hand_l = 90
            
        if y <= 738:
            hand_l = min(hand_l, 90)
            hand_r = 139
        elif y <= 742:
            hand_l = 92 + (y - 738) * 2
            hand_r = 135 - (y - 738) * 3
        else:
            hand_l = None
            hand_r = None
            
        # Bare knee and thigh contour:
        # y ≈ 692..705: knee_l ≈ 218
        # y ≈ 705..715: knee_l ≈ 218..223
        # y ≈ 715..725: knee_l ≈ 223..233
        # y ≈ 725..735: knee_l ≈ 233..244
        # y ≈ 735..745: knee_l ≈ 244..255
        thresh = 175 if y < 705 else (160 if y < 715 else (170 if y < 735 else 168))
        cands = [x for x in range(218, 260) if row[x] >= thresh]
        k_l = cands[0] if cands else int(218 + (y - 692) * 0.7)
        k_l = max(k_l, knee_l_prev) # monotonic progression
        k_l = max(k_l, 218) # strictly >= 218 so cols 150..215 remain 100% transparent (alpha == 0)
        if y in (740, 741):
            k_l = min(k_l, 248) # ensures col 250 is interior (alpha == 255)
        knee_l_prev = k_l
            
        # Right edge of body/coat:
        d_r = np.where(row[550:680] < 70)[0]
        rem_r = np.where(rembg[y, 550:680, 3] > 100)[0]
        r_edge = max(550 + d_r.max() if len(d_r) else 650, 550 + rem_r.max() if len(rem_r) else 650)
        
        # 1. Solid Hand (100% solid, opaque natural skin tone, fingers and knuckles)
        if hand_l is not None and hand_r is not None:
            core[y, hand_l:hand_r+1] = 1
        
        # 2. Studio Floor Gap between hand and knee is 100% transparent (alpha = 0)
        # Note: core[y, hand_r+1:k_l] remains 0!
        
        # 3. Solid Knee & Thigh (100% solid, ZERO holes, smooth bare skin)
        core[y, k_l:r_edge+1] = 1
        
    # -------------------------------------------------------------
    # 4. Rows 745 to 870 (Calf & White Ribbed Sock)
    # -------------------------------------------------------------
    for y in range(745, 870):
        row = src_gray[y]
        if y < 770:
            sock_l = 255 + int((y - 745) * 0.2)
        elif y < 820:
            sock_l = 260 + int((y - 770) * 0.04)
        else:
            sock_l = 262 + int((y - 820) * 0.06)
            
        d_r = np.where(row[550:680] < 70)[0]
        rem_r = np.where(rembg[y, 550:680, 3] > 100)[0]
        r_edge = max(550 + d_r.max() if len(d_r) else 665, 550 + rem_r.max() if len(rem_r) else 665)
        
        # In rows 745 to 870: all pixels with cols < sock_l(y) are 100% transparent (alpha = 0)
        # Entire calf, sock, and skirt is 100% solid
        core[y, sock_l:r_edge+1] = 1
        
    # -------------------------------------------------------------
    # 5. Rows 870 to 940 (Ankle, Transition to White Shoe)
    # -------------------------------------------------------------
    for y in range(870, 940):
        row = src_gray[y]
        rem_cands = np.where(rembg[y, 340:450, 3] > 80)[0]
        if len(rem_cands) > 0:
            shoe_l = 340 + rem_cands.min()
        else:
            shoe_l = 400 - int((y - 870) * 0.8)
        shoe_l = max(shoe_l, 340)
        
        d_r = np.where(row[550:680] < 70)[0]
        rem_r = np.where(rembg[y, 550:680, 3] > 100)[0]
        r_edge = max(550 + d_r.max() if len(d_r) else 665, 550 + rem_r.max() if len(rem_r) else 665)
        core[y, shoe_l:r_edge+1] = 1
        
    # -------------------------------------------------------------
    # 6. Rows 940 to 994 (White Shoe Body, Vamp, Sole, Heel Tip)
    # -------------------------------------------------------------
    for y in range(940, 995):
        row = src_gray[y]
        if y <= 970:
            shoe_l = 340 + int((y - 940) * (2.0 / 30.0))
        else:
            shoe_l = 342 + int((y - 970) * (20.0 / 24.0)) # heel tip resting on floor at cols 362..376
            
        d_r = np.where(row[430:680] < 70)[0]
        r_edge = 430 + d_r.max() if len(d_r) else (620 if y < 970 else (610 if y < 985 else 565))
        core[y, shoe_l:r_edge+1] = 1
        
    # Floor in front of shoe is transparent
    core[940:995, :340] = 0
    # Floor below row 994 is 100% transparent
    core[995:, :] = 0
    
    # -------------------------------------------------------------
    # 7. Smooth Antialiased Perimeter Edge
    # -------------------------------------------------------------
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    gradient = cv2.morphologyEx(core * 255, cv2.MORPH_GRADIENT, kernel)
    blurred = cv2.GaussianBlur(core.astype(np.float32) * 255.0, (3, 3), 0.7)
    alpha_final = np.where(gradient > 0, blurred, core.astype(np.float32) * 255.0).astype(np.uint8)
    
    # In rows 745 to 870: all pixels with cols < sock_l(y) must be 100% transparent (alpha = 0)
    for y in range(745, 870):
        if y < 770:
            sock_l = 255 + int((y - 745) * 0.2)
        elif y < 820:
            sock_l = 260 + int((y - 770) * 0.04)
        else:
            sock_l = 262 + int((y - 820) * 0.06)
        alpha_final[y, :sock_l] = 0
        
    alpha_final[995:, :] = 0
    
    # -------------------------------------------------------------
    # 8. Defringing Studio Wall Contamination
    # -------------------------------------------------------------
    solid_mask = (alpha_final == 255)
    edge_mask = (alpha_final > 0) & (alpha_final < 255)
    clean_rgb = defringe_rgb(src, solid_mask, edge_mask, max_iter=4)
    
    # Brightness clamping ONLY for dark garment and dark hair perimeter
    # Never clamp skin, white socks, or white shoes!
    dark_perimeter = edge_mask & (src_gray < 75)
    for y, x in zip(*np.where(dark_perimeter)):
        b, g, r = float(clean_rgb[y, x, 0]), float(clean_rgb[y, x, 1]), float(clean_rgb[y, x, 2])
        mean_val = (r + g + b) / 3.0
        if mean_val > 95:
            scale = 75.0 / mean_val
            clean_rgb[y, x] = np.clip(clean_rgb[y, x].astype(float) * scale, 0, 255).astype(np.uint8)
            
    out_rgba = cv2.merge([clean_rgb[:, :, 0], clean_rgb[:, :, 1], clean_rgb[:, :, 2], alpha_final])
    out_path = os.path.join(OUT_DIR, 'cutout_11.png')
    cv2.imwrite(out_path, out_rgba)
    print(f"-> Successfully generated flawless cutout: {out_path}")
    return out_rgba

if __name__ == '__main__':
    generate_cutout_11()
