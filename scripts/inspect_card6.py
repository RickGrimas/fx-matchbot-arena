import cv2
import numpy as np

im6 = cv2.imread("C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792405043929_a17b03da.png")
h, w, _ = im6.shape
print(f"im6: w={w}, h={h}")

# Check corners and background:
print("Top-left (0,0) BGR:", im6[0, 0])
print("Top-right (0, w-1) BGR:", im6[0, w-1])
print("Top 50 rows mean BGR:", im6[0:50, :].mean(axis=(0,1)))
print("Left 50 cols mean BGR:", im6[:, 0:50].mean(axis=(0,1)))
print("Right 50 cols mean BGR:", im6[:, w-50:].mean(axis=(0,1)))
print("Max BGR in background region (y < 80, x < 150):", im6[0:80, 0:150].max())
