import cv2
import numpy as np
import os

OUT_DIR = "c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts"
os.makedirs(OUT_DIR, exist_ok=True)
BRAIN_DIR = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8"

cards = [
    {
        'id': '06',
        'src': os.path.join(BRAIN_DIR, 'card_06_syndicate_baron_full_frame_1792433870206.jpg'),
        'white_thresh': 240,
        'min_size': 100
    },
    {
        'id': '07',
        'src': os.path.join(BRAIN_DIR, 'card_07_yellow_camo_complete_figure_1792433924303.jpg'),
        'white_thresh': 240,
        'min_size': 100
    },
    {
        'id': '08',
        'src': os.path.join(BRAIN_DIR, 'card_08_mummy_car_full_front_v2_1792433670486.jpg'),
        'white_thresh': 240,
        'min_size': 100
    },
    {
        'id': '09',
        'src': os.path.join(BRAIN_DIR, 'card_09_winter_duo_full_shoulders_1792433833565.jpg'),
        'white_thresh': 240,
        'min_size': 100
    },
    {
        'id': '10',
        'src': os.path.join(BRAIN_DIR, 'card_10_solar_falcon_full_limbs_1792433575831.jpg'),
        'white_thresh': 240,
        'min_size': 100
    }
]

for item in cards:
    cid = item['id']
    src = item['src']
    out_path = os.path.join(OUT_DIR, f"cutout_{cid}.png")
    
    im = cv2.imread(src)
    h, w, _ = im.shape
    
    is_white = (im[:, :, 0] >= item['white_thresh']) & (im[:, :, 1] >= item['white_thresh']) & (im[:, :, 2] >= item['white_thresh'])
    num, labels = cv2.connectedComponents(is_white.astype(np.uint8))
    
    bg_mask = np.zeros((h, w), dtype=bool)
    for i in range(1, num):
        comp = (labels == i)
        size = comp.sum()
        touches_border = (comp[0, :].any() or comp[-1, :].any() or comp[:, 0].any() or comp[:, -1].any())
        
        # Check if background component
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
    
    cv2.imwrite(out_path, rgba)
    print(f"-> Extracted cutout_{cid}.png ({w}x{h}), zeros={np.count_nonzero(alpha_final == 0)}, 255s={np.count_nonzero(alpha_final == 255)}")

print("All 5 uncropped cutouts extracted successfully!")
