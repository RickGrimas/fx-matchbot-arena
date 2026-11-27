import cv2
import numpy as np

im3 = cv2.imread("C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792173432824_e20eced4.jpg")
h, w, _ = im3.shape
print(f"im3 size: w={w}, h={h}")

# In Card 3, the operative is centered:
# Horns start at y=10 (top right horn) and y=40 (top left horn)
# Bottom feet go all the way to y=h-1 (y=1023)
# Left side: left knee is at x=90..180, y=550..820. The payphone is at x=0..120, y=120..540.
# Right side: right elbow/knee is at x=550..730, y=350..850.
# The blue sky window is on the right from x=530..768, y=0..380.
# The red booth roof is at the very top and corners.

mask = np.zeros((h, w), np.uint8)

# Initialize rect covering the operative from x=80 to x=720, y=10 to h-1
rect = (75, 10, 645, h - 15)

bgd = np.zeros((1, 65), np.float64)
fgd = np.zeros((1, 65), np.float64)

cv2.grabCut(im3, mask, rect, bgd, fgd, 5, cv2.GC_INIT_WITH_RECT)

alpha = np.where((mask == 2) | (mask == 0), 0, 255).astype('uint8')
cv2.imwrite("scripts/card3_grabcut_rect.png", cv2.merge([im3[:,:,0], im3[:,:,1], im3[:,:,2], alpha]))
print("Saved scripts/card3_grabcut_rect.png, foreground pixels:", np.count_nonzero(alpha))
