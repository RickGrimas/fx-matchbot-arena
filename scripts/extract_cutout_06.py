import cv2
import numpy as np
import os

OUT_DIR = "c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts"
os.makedirs(OUT_DIR, exist_ok=True)

# Process Card 6:
im6 = cv2.imread("C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792405043929_a17b03da.png")
h6, w6, _ = im6.shape

# Let's inspect BGR of suit vs background:
# Background is pitch black: max BGR is <= 14
# Suit at bottom (y=800..1023, x=100..660):
print("Suit pixel BGR at (y=900, x=200):", im6[900, 200])
print("Suit pixel BGR at (y=900, x=600):", im6[900, 600])
print("Black shirt BGR at (y=800, x=384):", im6[800, 384])
print("Background BGR at (y=100, x=100):", im6[100, 100])
print("Background BGR at (y=900, x=10):", im6[900, 10])
print("Background BGR at (y=900, x=750):", im6[900, 750])

# GrabCut on Card 6 with bounding rect around the man:
# Head top is at y=120, x=220..540
# Shoulders reach x=0..w at y=800..1024
mask6 = np.zeros((h6, w6), dtype=np.uint8)
rect6 = (10, 100, w6 - 20, h6 - 105)

bgd6 = np.zeros((1, 65), np.float64)
fgd6 = np.zeros((1, 65), np.float64)

cv2.grabCut(im6, mask6, rect6, bgd6, fgd6, 5, cv2.GC_INIT_WITH_RECT)
alpha6 = np.where((mask6 == 2) | (mask6 == 0), 0, 255).astype('uint8')

# Ensure border zeros
alpha6[0:95, :] = 0
alpha6[:, 0:5] = 0
alpha6[:, w6-5:w6] = 0

# Smooth alpha
alpha6 = cv2.GaussianBlur(alpha6, (3, 3), 0)
cv2.imwrite(os.path.join(OUT_DIR, "cutout_06.png"), cv2.merge([im6[:,:,0], im6[:,:,1], im6[:,:,2], alpha6]))
print(f"Saved cutout_06.png ({w6}x{h6})")
