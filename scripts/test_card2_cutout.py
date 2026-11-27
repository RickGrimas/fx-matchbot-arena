import cv2
import numpy as np

im2 = cv2.imread("C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792173418457_12ee0cab.png")
h, w, c = im2.shape
print(f"im2 size: w={w}, h={h}")

# Let's inspect brightness across columns and rows
gray2 = cv2.cvtColor(im2, cv2.COLOR_BGR2GRAY)

# Check background outside character:
# Top 20% (y = 0 to 200) has spotlight in center and dark wall on sides
print("Top row center gray:", gray2[0:150, w//2 - 50 : w//2 + 50].mean())
print("Top row left gray:", gray2[0:150, 0:100].mean())
print("Top row right gray:", gray2[0:150, w-100:w].mean())

# Spikes start around y = 220
print("Spike area (y 200-260, x 160-240) gray:", gray2[220:260, 160:240].mean())

# Let's check floodFill or GrabCut with precise background seeds:
# If we mark all borders as background, and provide background seeds:
# Border at x=0..w, y=0..150 is background (except spotlight center at top)
# Border at x=0..40, y=0..h is background
# Border at x=w-40..w, y=0..h is background
# Under right arm: let's check coordinates of right arm
