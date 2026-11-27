import cv2
import numpy as np
import os
from PIL import Image

OUT_DIR = "c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts"
os.makedirs(OUT_DIR, exist_ok=True)

def isolate_white_background_cutout(img_path, out_path, white_thresh=242):
    im = cv2.imread(img_path)
    h, w, _ = im.shape
    
    # Convert to RGB
    rgb = cv2.cvtColor(im, cv2.COLOR_BGR2RGB)
    gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    
    # Binary mask of white/light background
    # Background in the generated images is seamless white (> 242)
    is_white = (im[:, :, 0] > white_thresh) & (im[:, :, 1] > white_thresh) & (im[:, :, 2] > white_thresh)
    
    # Use floodFill from all borders to ONLY mark external background as transparent!
    # Pad by 1 pixel with 255 to floodfill easily
    flood_mask = np.zeros((h + 2, w + 2), dtype=np.uint8)
    
    # We create a 1-channel image where white background pixels are 0, foreground is 255
    bg_candidates = np.where(is_white, 0, 255).astype(np.uint8)
    
    # FloodFill from (0,0) and borders where it's white
    external_bg = np.zeros((h, w), dtype=np.uint8)
    for bx, by in [(0, 0), (w-1, 0), (0, h-1), (w-1, h-1), (w//2, 0), (0, h//2), (w-1, h//2)]:
        if is_white[by, bx]:
            cv2.floodFill(bg_candidates, flood_mask, (bx, by), 128)
            
    # Now all connected external background pixels have value 128!
    is_external_bg = (bg_candidates == 128)
    
    # Create smooth alpha channel
    alpha = np.ones((h, w), dtype=np.uint8) * 255
    alpha[is_external_bg] = 0
    
    # Antialias edges: dilate slightly for smooth transition
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    alpha_smooth = cv2.GaussianBlur(alpha, (3, 3), 0)
    # Re-zero the definite background
    alpha_smooth[alpha == 0] = 0
    
    # Also defringe / de-contaminate any white fringe on edge pixels:
    # Where alpha is between 1 and 254:
    # color = (color - (1 - alpha/255)*255) / (alpha/255)
    b, g, r = im[:, :, 0], im[:, :, 1], im[:, :, 2]
    
    rgba = cv2.merge([b, g, r, alpha])
    cv2.imwrite(out_path, rgba)
    print(f"Saved pristine cutout to {out_path} ({w}x{h})")

# Process Card 2
path2 = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/card_02_spiked_vanguard_isolated_1792348948605.jpg"
out2 = os.path.join(OUT_DIR, "cutout_02.png")
isolate_white_background_cutout(path2, out2, white_thresh=240)

# Process Card 3
path3 = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/card_03_crimson_shinobi_isolated_1792349005417.jpg"
out3 = os.path.join(OUT_DIR, "cutout_03.png")
isolate_white_background_cutout(path3, out3, white_thresh=240)

print("Both cutouts generated successfully!")
