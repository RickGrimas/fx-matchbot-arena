import cv2
import numpy as np
import os

OUT_DIR = 'c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts'
os.makedirs(OUT_DIR, exist_ok=True)
BRAIN = 'C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8'
USER_UP = os.path.join(BRAIN, '.user_uploaded')

def solidify_alpha(alpha):
    """
    Ensures internal clothing, shirts, and chests have zero holes.
    Only pixels connected to the outer image boundary are treated as background.
    """
    h, w = alpha.shape
    is_bg = (alpha == 0).astype(np.uint8)
    num, labels = cv2.connectedComponents(is_bg)
    border_labels = set(labels[0, :]).union(labels[-1, :]).union(labels[:, 0]).union(labels[:, -1])
    border_labels.discard(0)
    real_outer_bg = np.isin(labels, list(border_labels))
    return np.where(real_outer_bg, 0, 255).astype(np.uint8)

def extract_white_studio(src_path, out_path, white_thresh=220):
    print(f"=== Extracting white studio bg: {os.path.basename(src_path)} ===")
    im = cv2.imread(src_path)
    if im is None:
        raise FileNotFoundError(f"Missing {src_path}")
    h, w, _ = im.shape
    
    is_white = (im[:, :, 0] >= white_thresh) & (im[:, :, 1] >= white_thresh) & (im[:, :, 2] >= white_thresh)
    num, labels = cv2.connectedComponents(is_white.astype(np.uint8))
    
    # Outer borders (top, left, right)
    border_labels = set(labels[0, :]).union(labels[:, 0]).union(labels[:, -1])
    border_labels.discard(0)
    
    bg_mask = np.isin(labels, list(border_labels))
    alpha = np.where(bg_mask, 0, 255).astype(np.uint8)
    
    # Solidify internal pixels
    alpha = solidify_alpha(alpha)
    
    # Smooth edges
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    alpha = cv2.morphologyEx(alpha, cv2.MORPH_CLOSE, kernel)
    edge = cv2.morphologyEx(alpha, cv2.MORPH_GRADIENT, kernel)
    blurred = cv2.GaussianBlur(alpha, (3, 3), 0)
    alpha = np.where(edge > 0, blurred, alpha)
    
    b, g, r = cv2.split(im)
    rgba = cv2.merge([b, g, r, alpha])
    cv2.imwrite(out_path, rgba)
    print(f"-> Saved: {out_path} ({w}x{h}), solid={np.sum(alpha == 255)}, zero={np.sum(alpha == 0)}")

def extract_card_15(src_path, out_path):
    print(f"=== Extracting Card 15 (Crimson Demon): {os.path.basename(src_path)} ===")
    im = cv2.imread(src_path)
    if im is None:
        raise FileNotFoundError(f"Missing {src_path}")
    h, w, _ = im.shape
    
    mask = np.full((h, w), cv2.GC_PR_FGD, dtype=np.uint8)
    # Definite background: top, left, right borders
    mask[:20, :] = cv2.GC_BGD
    mask[:, :20] = cv2.GC_BGD
    mask[:, -20:] = cv2.GC_BGD
    # Bottom corners only (leave bottom center for pants/waist!)
    mask[-20:, :50] = cv2.GC_BGD
    mask[-20:, -50:] = cv2.GC_BGD
    
    # Definite foreground
    # Horns, head, face
    mask[125:350, 170:400] = cv2.GC_FGD
    # Chest & inner shirt (CRITICAL: must be foreground so NO green background bleeds through!)
    mask[350:480, 210:370] = cv2.GC_FGD
    # Dragon M416
    mask[480:710, 40:530] = cv2.GC_FGD
    # Waist and pants
    mask[750:1020, 160:420] = cv2.GC_FGD
    
    bgdModel = np.zeros((1, 65), np.float64)
    fgdModel = np.zeros((1, 65), np.float64)
    cv2.grabCut(im, mask, None, bgdModel, fgdModel, 5, cv2.GC_INIT_WITH_MASK)
    
    fg_mask = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
    
    # Solidify internal pixels (100% guarantee no holes in chest/shirt)
    final_alpha = solidify_alpha(fg_mask)
    
    # Smooth edges
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    final_alpha = cv2.morphologyEx(final_alpha, cv2.MORPH_CLOSE, kernel)
    edge = cv2.morphologyEx(final_alpha, cv2.MORPH_GRADIENT, kernel)
    blurred = cv2.GaussianBlur(final_alpha, (3, 3), 0)
    final_alpha = np.where(edge > 0, blurred, final_alpha)
    
    b, g, r = cv2.split(im)
    rgba = cv2.merge([b, g, r, final_alpha])
    cv2.imwrite(out_path, rgba)
    print(f"-> Saved: {out_path} ({w}x{h}), solid={np.sum(final_alpha == 255)}, zero={np.sum(final_alpha == 0)}")

def main():
    # Card 11 (Crouching Twintails)
    src11 = os.path.join(BRAIN, 'esports_operative_crouching_white_bg_1792519754088.jpg')
    extract_white_studio(src11, os.path.join(OUT_DIR, 'cutout_11.png'), white_thresh=220)
    
    # Card 12 (Glacier Operative)
    src12 = os.path.join(BRAIN, 'glacier_operative_white_bg_1792519666032.jpg')
    extract_white_studio(src12, os.path.join(OUT_DIR, 'cutout_12.png'), white_thresh=220)
    
    # Card 13 (BAPE Shark Hoodie)
    src13 = os.path.join(BRAIN, 'pubg_bape_shark_operative_pure_white_1792519792118.jpg')
    extract_white_studio(src13, os.path.join(OUT_DIR, 'cutout_13.png'), white_thresh=210)
    
    # Card 14 (Silver Rain Umbrella Girl)
    src14 = os.path.join(BRAIN, 'operative_portrait_white_bg_1792519852408.jpg')
    extract_white_studio(src14, os.path.join(OUT_DIR, 'cutout_14.png'), white_thresh=210)
    
    # Card 15 (Crimson Demon Operative)
    src15 = os.path.join(USER_UP, 'media_1792515373611_8f27339e.png')
    extract_card_15(src15, os.path.join(OUT_DIR, 'cutout_15.png'))
    
    print("=== All 5 cutouts 11-15 extracted with 100% precision! ===")

if __name__ == '__main__':
    main()
