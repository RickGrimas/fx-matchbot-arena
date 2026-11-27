import cv2
import numpy as np

im2 = cv2.imread("C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792173418457_12ee0cab.png")
h, w, _ = im2.shape

# Let's inspect the gap between neck and raised arm:
# y: 350 to 520, x: 300 to 460
gap_roi = im2[350:520, 300:460]
print("Gap ROI shape:", gap_roi.shape)
# Print min, mean, max BGR in the gap ROI
print("Gap ROI BGR mean:", gap_roi[:, :, 0].mean(), gap_roi[:, :, 1].mean(), gap_roi[:, :, 2].mean())

# Check pixel values where wood vs shoulder
# Shoulder / arm:
# Arm is at x=400..550, y=350..450
print("Raised arm skin/glove BGR:", im2[370, 480])
print("Raised wrist BGR:", im2[400, 470])
print("Shoulder strap BGR:", im2[500, 320])
print("Chest skin BGR:", im2[510, 350])
print("Dark wood in gap at (y=440, x=360) BGR:", im2[440, 360])
print("Dark wood in gap at (y=420, x=380) BGR:", im2[420, 380])
print("Dark wood in gap at (y=380, x=340) BGR:", im2[380, 340])
