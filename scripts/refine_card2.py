import cv2
import numpy as np

im2 = cv2.imread("C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792173418457_12ee0cab.png")
h, w, _ = im2.shape

# Initial rect for GrabCut:
# The character spans from x=0 to x=w, y=210 to y=h
# Let's run GrabCut with a mask where:
# - Definite Background (cv2.GC_BGD = 0):
#   - Top area above spikes: y < 210
#   - Top-left corner: y < 350, x < 150
#   - Top-right area outside arm: y < 320, x > 480
#   - Deep in the left arm gap: around x in [340, 390], y in [380, 440] where wood is dark!
#   - Left gap under chair: x in [0, 80], y in [520, 680]
# - Probable Foreground (cv2.GC_PR_FGD = 3):
#   - everywhere else where y >= 210

mask = np.full((h, w), cv2.GC_PR_FGD, dtype=np.uint8)

# Top background
mask[0:215, :] = cv2.GC_BGD
mask[0:350, 0:130] = cv2.GC_BGD
mask[0:320, 480:w] = cv2.GC_BGD

# Wood wall seeds in gap between neck and raised arm:
# In this region (y: 370..450, x: 330..410), wood has dark BGR:
for y in range(360, 460):
    for x in range(320, 420):
        b, g, r = int(im2[y, x, 0]), int(im2[y, x, 1]), int(im2[y, x, 2])
        # Dark wood is low brightness and brownish/grayish:
        # Check if it's the wooden plank:
        # Planks have r < 55, g < 45, b < 35, or (r-b) > 0 and r+g+b < 120
        if r < 55 and g < 45 and b < 35:
            mask[y, x] = cv2.GC_BGD

# Dark wood under right arm:
for y in range(540, 720):
    for x in range(0, 140):
        b, g, r = int(im2[y, x, 0]), int(im2[y, x, 1]), int(im2[y, x, 2])
        if r < 40 and g < 30 and b < 25:
            mask[y, x] = cv2.GC_BGD

# Definite Foreground seeds (points that are 100% character):
# Face center:
mask[330:420, 200:280] = cv2.GC_FGD
# Tank top center:
mask[530:650, 240:360] = cv2.GC_FGD
# Cargo pants center:
mask[750:900, 260:480] = cv2.GC_FGD
# Golden spikes:
mask[220:255, 170:215] = cv2.GC_FGD

bgd = np.zeros((1, 65), np.float64)
fgd = np.zeros((1, 65), np.float64)

cv2.grabCut(im2, mask, None, bgd, fgd, 6, cv2.GC_INIT_WITH_MASK)

alpha = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype('uint8')
cv2.imwrite("scripts/card2_refined.png", cv2.merge([im2[:,:,0], im2[:,:,1], im2[:,:,2], alpha]))
print("Saved scripts/card2_refined.png")
