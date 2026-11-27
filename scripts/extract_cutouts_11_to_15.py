import cv2
import numpy as np
import os

BRAIN = 'C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8'
OUT_DIR = 'c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts'
os.makedirs(OUT_DIR, exist_ok=True)

configs = [
    {
        'id': 11,
        'src': os.path.join(BRAIN, 'esports_operative_portrait_floating_bust_1792516261140.jpg'),
        'bg_type': 'grey_studio',
        'border_px': 20,
        'iter': 4
    },
    {
        'id': 12,
        'src': os.path.join(BRAIN, 'pubg_glacier_operative_1792516515934.jpg'),
        'bg_type': 'dark_studio',
        'border_px': 20,
        'iter': 4
    },
    {
        'id': 13,
        'src': os.path.join(BRAIN, 'tactical_bape_operative_portrait_1792516271042.jpg'),
        'bg_type': 'dark_studio',
        'border_px': 20,
        'iter': 4
    },
    {
        'id': 14,
        'src': os.path.join(BRAIN, 'esports_operative_portrait_v3_1792516237799.jpg'),
        'bg_type': 'dark_studio',
        'border_px': 20,
        'iter': 4
    },
    {
        'id': 15,
        'src': os.path.join(BRAIN, 'pubg_demon_operative_m416_1792516553250.jpg'),
        'bg_type': 'dark_studio',
        'border_px': 20,
        'iter': 4
    }
]

def extract_cutout(cfg):
    cid = cfg['id']
    src_path = cfg['src']
    out_path = os.path.join(OUT_DIR, f'cutout_{cid}.png')
    
    print(f"=== Extracting Cutout for Card {cid} ===")
    im = cv2.imread(src_path)
    if im is None:
        raise FileNotFoundError(f"Could not load {src_path}")
        
    h, w, _ = im.shape
    b_px = cfg['border_px']
    
    mask = np.full((h, w), cv2.GC_PR_FGD, dtype=np.uint8)
    
    # Outer borders are definitely background
    mask[:b_px, :] = cv2.GC_BGD
    mask[-b_px:, :] = cv2.GC_BGD
    mask[:, :b_px] = cv2.GC_BGD
    mask[:, -b_px:] = cv2.GC_BGD
    
    # Sample background color from border corners
    corners = np.vstack([
        im[:b_px, :b_px].reshape(-1, 3),
        im[:b_px, -b_px:].reshape(-1, 3),
        im[-b_px:, :b_px].reshape(-1, 3),
        im[-b_px:, -b_px:].reshape(-1, 3)
    ])
    bg_mean = corners.mean(axis=0)
    bg_std = corners.std(axis=0) + 1e-5
    
    # Distance to bg color
    color_diff = np.linalg.norm(im.astype(float) - bg_mean, axis=2)
    
    if cfg['bg_type'] == 'grey_studio':
        # Studio grey: pixels very close to bg_mean that connect to border
        diff_thresh = max(18.0, float(bg_std.mean() * 3.5))
        is_bg_candidate = color_diff < diff_thresh
        num, labels = cv2.connectedComponents(is_bg_candidate.astype(np.uint8))
        border_labels = set()
        border_labels.update(labels[:b_px, :].ravel())
        border_labels.update(labels[-b_px:, :].ravel())
        border_labels.update(labels[:, :b_px].ravel())
        border_labels.update(labels[:, -b_px:].ravel())
        border_labels.discard(0)
        bg_connected = np.isin(labels, list(border_labels))
        mask[bg_connected] = cv2.GC_BGD
        
    elif cfg['bg_type'] == 'dark_studio':
        # Dark studio: pixels that are dark and match border bg
        diff_thresh = max(22.0, float(bg_std.mean() * 3.5))
        is_bg_candidate = (color_diff < diff_thresh) & (im[:, :, 0] < 65) & (im[:, :, 1] < 65) & (im[:, :, 2] < 65)
        num, labels = cv2.connectedComponents(is_bg_candidate.astype(np.uint8))
        border_labels = set()
        border_labels.update(labels[:b_px, :].ravel())
        border_labels.update(labels[-b_px:, :].ravel())
        border_labels.update(labels[:, :b_px].ravel())
        border_labels.update(labels[:, -b_px:].ravel())
        border_labels.discard(0)
        bg_connected = np.isin(labels, list(border_labels))
        mask[bg_connected] = cv2.GC_BGD

    # Center box is probable/definite foreground
    cy_min, cy_max = int(h * 0.25), int(h * 0.70)
    cx_min, cx_max = int(w * 0.25), int(w * 0.75)
    # Only if not definitely background
    fg_area = (mask[cy_min:cy_max, cx_min:cx_max] != cv2.GC_BGD)
    mask[cy_min:cy_max, cx_min:cx_max][fg_area] = cv2.GC_PR_FGD
    
    # GrabCut
    bgdModel = np.zeros((1, 65), np.float64)
    fgdModel = np.zeros((1, 65), np.float64)
    cv2.grabCut(im, mask, None, bgdModel, fgdModel, cfg['iter'], cv2.GC_INIT_WITH_MASK)
    
    fg_mask = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
    
    # Clean small isolated specks
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_CLOSE, kernel)
    
    # Feather alpha edges slightly (Gaussian blur on edge only)
    edge = cv2.morphologyEx(fg_mask, cv2.MORPH_GRADIENT, kernel)
    blurred_mask = cv2.GaussianBlur(fg_mask, (3, 3), 0)
    final_alpha = np.where(edge > 0, blurred_mask, fg_mask)
    
    b, g, r = cv2.split(im)
    rgba = cv2.merge([b, g, r, final_alpha])
    cv2.imwrite(out_path, rgba)
    print(f"-> Saved: {out_path} ({w}x{h})")

def main():
    for c in configs:
        extract_cutout(c)
    print("=== All cutouts 11-15 extracted successfully! ===")

if __name__ == '__main__':
    main()
