import cv2
import numpy as np
import os

OUT_DIR = 'c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts'
os.makedirs(OUT_DIR, exist_ok=True)
BRAIN = 'C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8'

def extract_white_bg(src_path, out_path, white_thresh=225, feather=True):
    """
    Extracts foreground from a solid white/light studio background using connected components
    from all image borders, ensuring zero holes inside the character.
    """
    im = cv2.imread(src_path)
    h, w, _ = im.shape
    
    # White background mask
    is_white = (im[:, :, 0] >= white_thresh) & (im[:, :, 1] >= white_thresh) & (im[:, :, 2] >= white_thresh)
    
    # Connected components
    num, labels = cv2.connectedComponents(is_white.astype(np.uint8))
    
    # Find labels that touch outer borders (top, left, right)
    border_labels = set()
    border_labels.update(labels[0, :])
    border_labels.update(labels[:, 0])
    border_labels.update(labels[:, -1])
    # Also top corners
    border_labels.discard(0)
    
    bg_mask = np.isin(labels, list(border_labels))
    
    alpha = np.where(bg_mask, 0, 255).astype(np.uint8)
    
    if feather:
        # Smooth alpha edge
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        alpha = cv2.morphologyEx(alpha, cv2.MORPH_CLOSE, kernel)
        edge = cv2.morphologyEx(alpha, cv2.MORPH_GRADIENT, kernel)
        blurred = cv2.GaussianBlur(alpha, (3, 3), 0)
        alpha = np.where(edge > 0, blurred, alpha)
        
    b, g, r = cv2.split(im)
    rgba = cv2.merge([b, g, r, alpha])
    cv2.imwrite(out_path, rgba)
    print(f"-> Extracted {os.path.basename(out_path)}: non-zero alpha={np.sum(alpha > 0)}, zero alpha={np.sum(alpha == 0)}")

# Test Card 11
src11 = os.path.join(BRAIN, 'esports_operative_crouching_white_bg_1792519754088.jpg')
extract_white_bg(src11, os.path.join(OUT_DIR, 'cutout_11_test.png'), white_thresh=220)

# Test Card 12
src12 = os.path.join(BRAIN, 'glacier_operative_white_bg_1792519666032.jpg')
extract_white_bg(src12, os.path.join(OUT_DIR, 'cutout_12_test.png'), white_thresh=220)

# Test Card 13
src13 = os.path.join(BRAIN, 'pubg_bape_shark_operative_pure_white_1792519792118.jpg')
extract_white_bg(src13, os.path.join(OUT_DIR, 'cutout_13_test.png'), white_thresh=210)

# Test Card 14
src14 = os.path.join(BRAIN, 'operative_portrait_white_bg_1792519852408.jpg')
extract_white_bg(src14, os.path.join(OUT_DIR, 'cutout_14_test.png'), white_thresh=210)
