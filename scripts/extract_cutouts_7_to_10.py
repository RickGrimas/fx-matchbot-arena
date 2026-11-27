import cv2
import numpy as np
import os

OUT_DIR = "c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts"
os.makedirs(OUT_DIR, exist_ok=True)
BRAIN_DIR = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8"

cards_info = [
    {
        'id': '07',
        'src': os.path.join(BRAIN_DIR, 'card_07_yellow_camo_isolated_1792405699272.jpg'),
        'white_thresh': 240,
        'min_size': 150
    },
    {
        'id': '08',
        'src': os.path.join(BRAIN_DIR, 'card_08_mummy_car_isolated_1792405737559.jpg'),
        'white_thresh': 240,
        'min_size': 150
    },
    {
        'id': '09',
        'src': os.path.join(BRAIN_DIR, 'card_09_winter_duo_isolated_1792405812737.jpg'),
        'white_thresh': 240,
        'min_size': 150
    },
    {
        'id': '10',
        'src': os.path.join(BRAIN_DIR, 'card_10_solar_falcon_isolated_1792405882866.jpg'),
        'white_thresh': 240,
        'min_size': 150
    }
]

for item in cards_info:
    cid = item['id']
    src = item['src']
    out = os.path.join(OUT_DIR, f"cutout_{cid}.png")
    
    im = cv2.imread(src)
    h, w, _ = im.shape
    
    # White background detection
    # Any pixel where all 3 channels >= white_thresh
    is_white = (im[:, :, 0] >= item['white_thresh']) & (im[:, :, 1] >= item['white_thresh']) & (im[:, :, 2] >= item['white_thresh'])
    num, labels = cv2.connectedComponents(is_white.astype(np.uint8))
    
    bg_mask = np.zeros((h, w), dtype=bool)
    for i in range(1, num):
        comp = (labels == i)
        size = comp.sum()
        touches_border = (comp[0, :].any() or comp[-1, :].any() or comp[:, 0].any() or comp[:, -1].any())
        
        # External background touches border or is an interior white gap (between legs/arms)
        if touches_border or size >= item['min_size']:
            bg_mask[comp] = True
            
    alpha = np.where(bg_mask, 0, 255).astype(np.uint8)
    
    # Smooth alpha edges
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    alpha_blurred = cv2.GaussianBlur(alpha, (3, 3), 0)
    alpha_final = np.where(alpha == 0, 0, alpha_blurred)
    alpha_eroded = cv2.erode(alpha, kernel, iterations=1)
    alpha_final[alpha_eroded == 255] = 255
    
    b, g, r = im[:, :, 0], im[:, :, 1], im[:, :, 2]
    rgba = cv2.merge([b, g, r, alpha_final])
    
    cv2.imwrite(out, rgba)
    print(f"-> Saved {out} ({w}x{h}), transparent pixels: {(alpha_final == 0).sum()}")

print("All cutouts 07 to 10 successfully created!")
