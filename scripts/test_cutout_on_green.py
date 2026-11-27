import cv2
import numpy as np

for num in ["02", "03"]:
    cutout = cv2.imread(f"c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts/cutout_{num}.png", cv2.IMREAD_UNCHANGED)
    h, w, _ = cutout.shape
    
    # Create dark neon green test background
    test_bg = np.zeros((h, w, 3), dtype=np.uint8)
    test_bg[:, :] = (14, 46, 6) # Dark green
    
    # Add neon green grid lines
    for x in range(0, w, 40):
        test_bg[:, x] = (74, 222, 128)
    for y in range(0, h, 40):
        test_bg[y, :] = (74, 222, 128)
        
    alpha = cutout[:, :, 3].astype(float) / 255.0
    for c in range(3):
        test_bg[:, :, c] = (cutout[:, :, c] * alpha + test_bg[:, :, c] * (1.0 - alpha)).astype(np.uint8)
        
    cv2.imwrite(f"scripts/test_green_bg_{num}.png", test_bg)
    print(f"Saved scripts/test_green_bg_{num}.png")
