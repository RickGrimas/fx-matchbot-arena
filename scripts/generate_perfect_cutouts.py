"""
generate_perfect_cutouts.py
Creates studio-grade cutouts for cards 1 to 5 using OpenCV GrabCut + color refinement.
"""

import cv2
import numpy as np
import os

BASE_UPLOAD = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded"
OUT_DIR = "c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts"
os.makedirs(OUT_DIR, exist_ok=True)

# -------------------------------------------------------------
# CARD 1: Raven Valkyrie
# -------------------------------------------------------------
print("Processing Card 1...")
img1 = cv2.imread(os.path.join(BASE_UPLOAD, "media_1792173406411_cb1e5a8e.png"))
h1, w1 = img1.shape[:2]
m1 = np.zeros((h1, w1), np.uint8)
r1 = (int(w1 * 0.04), int(h1 * 0.08), int(w1 * 0.92), int(h1 * 0.92))
cv2.grabCut(img1, m1, r1, np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64), 5, cv2.GC_INIT_WITH_RECT)
alpha1 = np.where((m1 == 2) | (m1 == 0), 0, 255).astype('uint8')

# Clean desert sand patch between hand and neck
b1, g1, r1_ch = img1[:, :, 0], img1[:, :, 1], img1[:, :, 2]
desert_patch = (r1_ch > 140) & (g1 > 120) & (b1 < 140) & (r1_ch > b1 + 15)
yy1, xx1 = np.mgrid[:h1, :w1]
in_box1 = (xx1 >= int(w1 * 0.20)) & (xx1 <= int(w1 * 0.44)) & (yy1 >= int(h1 * 0.20)) & (yy1 <= int(h1 * 0.46))
alpha1[desert_patch & in_box1] = 0
alpha1 = cv2.GaussianBlur(alpha1, (5, 5), 0)
cv2.imwrite(os.path.join(OUT_DIR, "cutout_01.png"), cv2.merge([b1, g1, r1_ch, alpha1]))

# -------------------------------------------------------------
# CARD 2: Spiked Vanguard
# -------------------------------------------------------------
print("Processing Card 2...")
img2 = cv2.imread(os.path.join(BASE_UPLOAD, "media_1792173418457_12ee0cab.png"))
h2, w2 = img2.shape[:2]
m2 = np.zeros((h2, w2), np.uint8)
r2 = (int(w2 * 0.04), int(h2 * 0.21), int(w2 * 0.92), int(h2 * 0.78))
cv2.grabCut(img2, m2, r2, np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64), 5, cv2.GC_INIT_WITH_RECT)
alpha2 = np.where((m2 == 2) | (m2 == 0), 0, 255).astype('uint8')
# Clear anything above spikes y=0.21
alpha2[0:int(h2 * 0.21), :] = 0
alpha2 = cv2.GaussianBlur(alpha2, (5, 5), 0)
cv2.imwrite(os.path.join(OUT_DIR, "cutout_02.png"), cv2.merge([img2[:, :, 0], img2[:, :, 1], img2[:, :, 2], alpha2]))

# -------------------------------------------------------------
# CARD 3: Crimson Shinobi
# -------------------------------------------------------------
print("Processing Card 3...")
img3 = cv2.imread(os.path.join(BASE_UPLOAD, "media_1792173432824_e20eced4.jpg"))
h3, w3 = img3.shape[:2]
m3 = np.zeros((h3, w3), np.uint8)
r3 = (int(w3 * 0.05), int(h3 * 0.02), int(w3 * 0.90), int(h3 * 0.96))
cv2.grabCut(img3, m3, r3, np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64), 4, cv2.GC_INIT_WITH_RECT)
alpha3 = np.where((m3 == 2) | (m3 == 0), 0, 255).astype('uint8')

# Clear blue sky outside booth
yy3, xx3 = np.mgrid[:h3, :w3]
b3, g3, r3_ch = img3[:, :, 0], img3[:, :, 1], img3[:, :, 2]
blue_sky = (b3 > r3_ch * 1.25) & (b3 > 110) & (yy3 < int(h3 * 0.35))
alpha3[blue_sky] = 0
alpha3 = cv2.GaussianBlur(alpha3, (5, 5), 0)
cv2.imwrite(os.path.join(OUT_DIR, "cutout_03.png"), cv2.merge([b3, g3, r3_ch, alpha3]))

# -------------------------------------------------------------
# CARD 4: Platinum Phantom
# -------------------------------------------------------------
print("Processing Card 4...")
img4 = cv2.imread(os.path.join(BASE_UPLOAD, "media_1792173517582_4f8d61f4.png"))
h4, w4 = img4.shape[:2]
m4 = np.zeros((h4, w4), np.uint8)
r4 = (int(w4 * 0.08), 2, int(w4 * 0.84), int(h4 * 0.96))
cv2.grabCut(img4, m4, r4, np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64), 5, cv2.GC_INIT_WITH_RECT)
alpha4 = np.where((m4 == 2) | (m4 == 0), 0, 255).astype('uint8')

# Fill platinum hair highlights
yy4, xx4 = np.mgrid[:h4, :w4]
b4, g4, r4_ch = img4[:, :, 0], img4[:, :, 1], img4[:, :, 2]
bright4 = 0.299 * r4_ch + 0.587 * g4 + 0.114 * b4
hair_box = (xx4 >= int(w4 * 0.30)) & (xx4 <= int(w4 * 0.70)) & (yy4 >= int(h4 * 0.02)) & (yy4 <= int(h4 * 0.20))
alpha4[hair_box & (bright4 > 140)] = 255
alpha4 = cv2.GaussianBlur(alpha4, (5, 5), 0)
cv2.imwrite(os.path.join(OUT_DIR, "cutout_04.png"), cv2.merge([b4, g4, r4_ch, alpha4]))

# -------------------------------------------------------------
# CARD 5: Shadow Viper
# -------------------------------------------------------------
print("Processing Card 5...")
img5 = cv2.imread(os.path.join(BASE_UPLOAD, "media_1792173590644_2e6bb981.png"))
h5, w5 = img5.shape[:2]
m5 = np.zeros((h5, w5), np.uint8)
r5 = (int(w5 * 0.05), 2, int(w5 * 0.90), int(h5 * 0.96))
cv2.grabCut(img5, m5, r5, np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64), 4, cv2.GC_INIT_WITH_RECT)
alpha5 = np.where((m5 == 2) | (m5 == 0), 0, 255).astype('uint8')
alpha5 = cv2.GaussianBlur(alpha5, (5, 5), 0)
cv2.imwrite(os.path.join(OUT_DIR, "cutout_05.png"), cv2.merge([img5[:, :, 0], img5[:, :, 1], img5[:, :, 2], alpha5]))

print("All 5 cutouts successfully generated in cutouts/ folder!")
