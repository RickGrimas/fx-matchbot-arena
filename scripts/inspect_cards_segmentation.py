import cv2
import numpy as np
import os

BASE_UPLOAD = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded"
src2 = os.path.join(BASE_UPLOAD, "media_1792173418457_12ee0cab.png")
src3 = os.path.join(BASE_UPLOAD, "media_1792173432824_e20eced4.jpg")

im2 = cv2.imread(src2)
im3 = cv2.imread(src3)

print("Image 2 shape:", im2.shape)
print("Image 3 shape:", im3.shape)

# Card 2 analysis:
# Top corners: (0,0), (0, w2-1)
print("Card 2 top-left (0,0) BGR:", im2[10, 10])
print("Card 2 top-right BGR:", im2[10, im2.shape[1]-10])
print("Card 2 wooden wall at (100, 50) BGR:", im2[100, 50])
print("Card 2 wooden wall at (300, 50) BGR:", im2[300, 50])
print("Card 2 wooden wall at (500, 50) BGR:", im2[500, 50])

# Character features:
# Helmet spikes at approx y=250..300, x=300..450
print("Card 2 spike area max/min:")
# Let's check brightness
hsv2 = cv2.cvtColor(im2, cv2.COLOR_BGR2HSV)
print("Card 2 HSV V-channel min/max:", hsv2[:, :, 2].min(), hsv2[:, :, 2].max())
print("Card 2 HSV S-channel min/max:", hsv2[:, :, 1].min(), hsv2[:, :, 1].max())

# Card 3 analysis:
hsv3 = cv2.cvtColor(im3, cv2.COLOR_BGR2HSV)
print("Card 3 HSV shape:", hsv3.shape)
# Booth red color vs character black suit vs gold armor
print("Card 3 top-center red booth roof (y=20, x=w/2):", im3[20, im3.shape[1]//2])
print("Card 3 blue sky (y=200, x=w-30):", im3[200, im3.shape[1]-30])
print("Card 3 horn tip:", im3[int(im3.shape[0]*0.08), int(im3.shape[1]*0.43)])
