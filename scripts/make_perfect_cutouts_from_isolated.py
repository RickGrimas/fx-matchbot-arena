import cv2
import numpy as np
import os
import shutil

ARTIFACT_DIR = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8"
OUT_DIR = "c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts"
os.makedirs(OUT_DIR, exist_ok=True)

def process_card_cutout(img_path, out_png_path, bg_component_thresh=150, white_val=240):
    im = cv2.imread(img_path)
    h, w, _ = im.shape
    
    # White background mask
    is_white = (im[:, :, 0] >= white_val) & (im[:, :, 1] >= white_val) & (im[:, :, 2] >= white_val)
    
    num, labels = cv2.connectedComponents(is_white.astype(np.uint8))
    
    # Identify which components are background:
    # A component is background if it touches any image border OR has size > bg_component_thresh
    # and is not inside the character body.
    # In both images, the character body (suit, skin, pants, armor) is dark, golden, beige or skin tone.
    bg_mask = np.zeros((h, w), dtype=bool)
    
    for i in range(1, num):
        comp_pixels = (labels == i)
        size = comp_pixels.sum()
        
        # Check if it touches border
        touches_border = (
            comp_pixels[0, :].any() or comp_pixels[-1, :].any() or
            comp_pixels[:, 0].any() or comp_pixels[:, -1].any()
        )
        
        # In Card 2 and Card 3, any white component with size > 150 is background (gaps or exterior)
        if touches_border or size > bg_component_thresh:
            bg_mask[comp_pixels] = True
            
    # For edges: smooth alpha
    alpha = np.where(bg_mask, 0, 255).astype(np.uint8)
    
    # Refine edge: feather by 1-2 pixels
    # Find boundary between foreground and background
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    alpha_blurred = cv2.GaussianBlur(alpha, (3, 3), 0)
    alpha_final = np.where(alpha == 0, 0, alpha_blurred)
    # Ensure strong core is 255
    alpha_eroded = cv2.erode(alpha, kernel, iterations=1)
    alpha_final[alpha_eroded == 255] = 255
    
    b, g, r = im[:, :, 0], im[:, :, 1], im[:, :, 2]
    rgba = cv2.merge([b, g, r, alpha_final])
    
    cv2.imwrite(out_png_path, rgba)
    print(f"Successfully wrote {out_png_path} ({w}x{h})")

# Process Card 2
src2 = os.path.join(ARTIFACT_DIR, "card_02_spiked_vanguard_isolated_1792348948605.jpg")
dst2 = os.path.join(OUT_DIR, "cutout_02.png")
process_card_cutout(src2, dst2)

# Process Card 3
src3 = os.path.join(ARTIFACT_DIR, "card_03_crimson_shinobi_isolated_1792349005417.jpg")
dst3 = os.path.join(OUT_DIR, "cutout_03.png")
process_card_cutout(src3, dst3)

print("Cutouts ready!")
