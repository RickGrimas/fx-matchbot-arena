import cv2
import numpy as np
import os

OUT_DIR = 'c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts'
os.makedirs(OUT_DIR, exist_ok=True)
BRAIN = 'C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8'
USER_UP = os.path.join(BRAIN, '.user_uploaded')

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

def refine_card_11():
    print("=== Refining Card 11 (Noir Crouching Twintail) ===")
    src_path = os.path.join(USER_UP, 'media_1792521598080_d0abdee0.png')
    base_path = os.path.join(OUT_DIR, 'rembg_full_11.png')
    
    src = cv2.imread(src_path)
    base = cv2.imread(base_path, cv2.IMREAD_UNCHANGED)
    if src is None or base is None:
        raise FileNotFoundError("Missing Card 11 source or baseline!")
        
    h, w, _ = src.shape
    src_gray = cv2.cvtColor(src, cv2.COLOR_BGR2GRAY)
    
    # 1. Base clean core
    core = np.zeros((h, w), dtype=np.uint8)
    
    # Upper body (rows 0 to 600): solid clean core from rembg (area >= 120)
    core[:600, :] = (base[:600, :, 3] >= 120).astype(np.uint8)
    
    # Keep largest CC for upper body
    num_u, labels_u, stats_u, _ = cv2.connectedComponentsWithStats(core[:600, :])
    if num_u > 1:
        largest_u = 1 + np.argmax(stats_u[1:, cv2.CC_STAT_AREA])
        core[:600, :] = (labels_u == largest_u).astype(np.uint8)
        
    # 2. Rows 600..715:
    # Left arm (x in [88..260])
    core[600:715, :260] = (base[600:715, :260, 3] >= 120).astype(np.uint8)
    for y in range(600, 715):
        d_x = np.where(src_gray[y, 550:660] < 70)[0]
        r_edge = 550 + d_x.max() if len(d_x) > 0 else 640
        l_x = np.where(base[y, 180:300, 3] >= 120)[0]
        l_edge = 180 + l_x.min() if len(l_x) > 0 else 200
        core[y, l_edge:r_edge+1] = 1
        
    # 3. Rows 715..800:
    # Left arm/hand
    core[715:800, :200] = (base[715:800, :200, 3] >= 120).astype(np.uint8)
    # Background window between left arm and leg
    core[715:800, 135:260] = 0
    # Lower body / legs / socks / coat
    for y in range(715, 800):
        d_x = np.where(src_gray[y, 550:680] < 70)[0]
        r_edge = 550 + d_x.max() if len(d_x) > 0 else 660
        l_leg = np.where(base[y, 250:300, 3] >= 120)[0]
        l_edge = 250 + l_leg.min() if len(l_leg) > 0 else 262
        core[y, l_edge:r_edge+1] = 1
        
    # 4. Rows 800..865:
    core[800:865, :260] = 0
    for y in range(800, 865):
        d_x = np.where(src_gray[y, 550:680] < 70)[0]
        r_edge = 550 + d_x.max() if len(d_x) > 0 else 668
        l_shoe = np.where(base[y, 255:280, 3] >= 120)[0]
        l_edge = 255 + l_shoe.min() if len(l_shoe) > 0 else 261
        core[y, l_edge:r_edge+1] = 1
        
    # 5. Rows 865..873:
    for y in range(865, 873):
        core[y, :265] = 0
        toe_x = np.where(src_gray[y, 265:320] < 60)[0]
        if len(toe_x) > 0:
            core[y, 265+toe_x.min():265+toe_x.max()+1] = 1
        d_x = np.where(src_gray[y, 550:680] < 70)[0]
        r_edge = 550 + d_x.max() if len(d_x) > 0 else 670
        core[y, 420:r_edge+1] = 1
        
    # 6. Rows 873..994: strictly coat and back shoe!
    core[873:, :420] = 0
    for y in range(873, 994):
        dark_cols = np.where(src_gray[y, 420:680] < 65)[0]
        if len(dark_cols) > 0:
            mn = 420 + dark_cols.min()
            mx = 420 + dark_cols.max()
            core[y, mn:mx+1] = 1
            
    # Strictly zero below row 994
    core[994:, :] = 0
    
    # 7. Smooth antialiased perimeter edge
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    gradient = cv2.morphologyEx(core * 255, cv2.MORPH_GRADIENT, kernel)
    blurred = cv2.GaussianBlur(core.astype(np.float32) * 255.0, (3, 3), 0.7)
    alpha_final = np.where(gradient > 0, blurred, core.astype(np.float32) * 255.0).astype(np.uint8)
    
    # 8. Defringe edge pixels
    solid_mask = (alpha_final == 255)
    edge_mask = (alpha_final > 0) & (alpha_final < 255)
    clean_rgb = defringe_rgb(src, solid_mask, edge_mask, max_iter=4)
    
    # Wall defringing for dark clothes and hair (NOT socks/skin)
    dark_perimeter = edge_mask & ((clean_rgb[:, :, 0] < 80) | (np.arange(w) < 260) | (np.arange(w) > 460))
    for y, x in zip(*np.where(dark_perimeter)):
        b, g, r = float(clean_rgb[y, x, 0]), float(clean_rgb[y, x, 1]), float(clean_rgb[y, x, 2])
        mean_val = (r + g + b) / 3.0
        if mean_val > 95:
            scale = 75.0 / mean_val
            clean_rgb[y, x] = np.clip(clean_rgb[y, x].astype(float) * scale, 0, 255).astype(np.uint8)
            
    alpha_final[994:, :] = 0
    out_rgba = cv2.merge([clean_rgb[:, :, 0], clean_rgb[:, :, 1], clean_rgb[:, :, 2], alpha_final])
    out_path = os.path.join(OUT_DIR, 'cutout_11.png')
    cv2.imwrite(out_path, out_rgba)
    print(f"-> Saved Card 11 to {out_path}")
    return out_rgba

def refine_card_15():
    print("=== Refining Card 15 (Crimson Demon Operative) ===")
    src_path = os.path.join(USER_UP, 'media_1792515373611_8f27339e.png')
    base_path = os.path.join(OUT_DIR, 'rembg_full_15.png')
    
    src = cv2.imread(src_path)
    base = cv2.imread(base_path, cv2.IMREAD_UNCHANGED)
    if src is None or base is None:
        raise FileNotFoundError("Missing Card 15 source or baseline!")
        
    h, w, _ = src.shape
    a = base[:, :, 3].copy()
    
    # 1. Clean border regions
    a[:, :20] = 0
    a[:100, :] = 0
    a[:680, 560:] = 0
    
    # 2. Main component of foreground
    num, labels, stats, _ = cv2.connectedComponentsWithStats((a > 30).astype(np.uint8))
    largest = 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])
    a[labels != largest] = 0
    
    # 3. Solid core: alpha >= 120
    core = (a >= 120).astype(np.uint8)
    
    # Keep largest connected component of core to remove any floating background boxes
    num_c, labels_c, stats_c, _ = cv2.connectedComponentsWithStats(core)
    largest_c = 1 + np.argmax(stats_c[1:, cv2.CC_STAT_AREA])
    core = (labels_c == largest_c).astype(np.uint8)
    
    # Fill small pinholes (area < 40) inside character body
    is_zero = (core == 0).astype(np.uint8)
    num_z, labels_z, stats_z, _ = cv2.connectedComponentsWithStats(is_zero)
    border_z = set(labels_z[0, :]).union(labels_z[-1, :]).union(labels_z[:, 0]).union(labels_z[:, -1])
    border_z.discard(0)
    for i in range(1, num_z):
        if i not in border_z and stats_z[i, cv2.CC_STAT_AREA] < 40:
            core[labels_z == i] = 1
            
    # 4. Smooth antialiased perimeter edge
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    gradient = cv2.morphologyEx(core * 255, cv2.MORPH_GRADIENT, kernel)
    blurred = cv2.GaussianBlur(core.astype(np.float32) * 255.0, (3, 3), 0.7)
    alpha_final = np.where(gradient > 0, blurred, core.astype(np.float32) * 255.0).astype(np.uint8)
    
    # 5. Defringe edge pixels
    solid_mask = (alpha_final == 255)
    edge_mask = (alpha_final > 0) & (alpha_final < 255)
    clean_rgb = defringe_rgb(src, solid_mask, edge_mask, max_iter=4)
    
    # Suppress bright light / flare fringes along all perimeter pixels
    for y, x in zip(*np.where(edge_mask)):
        b, g, r = float(clean_rgb[y, x, 0]), float(clean_rgb[y, x, 1]), float(clean_rgb[y, x, 2])
        mean_val = (r + g + b) / 3.0
        if mean_val > 100:
            scale = 80.0 / mean_val
            clean_rgb[y, x] = np.clip(clean_rgb[y, x].astype(float) * scale, 0, 255).astype(np.uint8)
            
    # Enforce clean borders
    alpha_final[:, :20] = 0
    alpha_final[:100, :] = 0
    alpha_final[:680, 560:] = 0
    
    out_rgba = cv2.merge([clean_rgb[:, :, 0], clean_rgb[:, :, 1], clean_rgb[:, :, 2], alpha_final])
    out_path = os.path.join(OUT_DIR, 'cutout_15.png')
    cv2.imwrite(out_path, out_rgba)
    print(f"-> Saved Card 15 to {out_path}")
    return out_rgba

if __name__ == '__main__':
    refine_card_11()
    refine_card_15()
    print("=== Cutouts 11 and 15 refined successfully! ===")
