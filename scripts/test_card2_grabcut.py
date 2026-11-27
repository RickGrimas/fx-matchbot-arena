import cv2
import numpy as np

im2 = cv2.imread("C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792173418457_12ee0cab.png")
h, w, _ = im2.shape

# Let's inspect coordinates of the character:
# Spikes are at approx y=220, x=160..240
# Head & face: y=250..450, x=140..320
# Left arm (holding helmet): y=330..530, x=290..560
# Right arm (on chair): y=560..630, x=10..180
# Tank top / torso: y=480..720, x=170..420
# Pants: y=700..1024, x=170..585
# Chair: left wooden post y=580..1024, x=60..220

# If we run GrabCut initialized with a bounding box around the character:
# y from 215 to 1024, x from 50 to 570
mask = np.zeros((h, w), np.uint8)
rect = (50, 215, 520, 1024 - 215)

bgd = np.zeros((1, 65), np.float64)
fgd = np.zeros((1, 65), np.float64)

cv2.grabCut(im2, mask, rect, bgd, fgd, 6, cv2.GC_INIT_WITH_RECT)

# Check what GrabCut identified:
alpha = np.where((mask == 2) | (mask == 0), 0, 255).astype('uint8')
cv2.imwrite("scripts/card2_grabcut_rect.png", cv2.merge([im2[:,:,0], im2[:,:,1], im2[:,:,2], alpha]))
print("Saved scripts/card2_grabcut_rect.png, foreground pixels:", np.count_nonzero(alpha))
