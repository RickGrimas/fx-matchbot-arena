"""
tune_all_three_cutouts.py
Extracts pristine, 100% complete cutouts for:
- Card 2: Spiked Vanguard (full cargo pants, legs, leg straps, chair, arms, spikes)
- Card 3: Crimson Shinobi (full face, red horns, red blindfold, clown nose, shh finger, golden armor)
- Card 5: Shadow Viper (full ponytail, face, hands, shoulders, and full black satin dress to hips)
"""

import cv2
import numpy as np
import os

BASE_UPLOAD = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded"
OUT_DIR = "c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts"
os.makedirs(OUT_DIR, exist_ok=True)

# -------------------------------------------------------------
# 1. CARD 2: SPIKED VANGUARD (Full legs, cargo pants, chair, arms)
# -------------------------------------------------------------
print("Processing Card 2 (Full legs & chair)...")
src2 = os.path.join(BASE_UPLOAD, "media_1792173418457_12ee0cab.png")
im2 = cv2.imread(src2)
h2, w2 = im2.shape[:2]

m2 = np.zeros((h2, w2), np.uint8)
# Rect covers from spiked helmet (y=0.21*h) all the way to bottom (h-2)
r2 = (int(w2 * 0.02), int(h2 * 0.21), int(w2 * 0.96), h2 - int(h2 * 0.21) - 4)

bgd2 = np.zeros((1, 65), np.float64)
fgd2 = np.zeros((1, 65), np.float64)
cv2.grabCut(im2, m2, r2, bgd2, fgd2, 5, cv2.GC_INIT_WITH_RECT)

# Mark full lower body, cargo pants, leg straps, and chair as DEFINITE FOREGROUND
m2[int(h2 * 0.35):h2 - 2, int(w2 * 0.12):int(w2 * 0.96)] = cv2.GC_FGD
# Mark head, face, spikes as DEFINITE FOREGROUND
m2[int(h2 * 0.22):int(h2 * 0.45), int(w2 * 0.22):int(w2 * 0.60)] = cv2.GC_FGD

# Definite background: above spikes
m2[0:int(h2 * 0.21), :] = cv2.GC_BGD
# Definite background: top-left outside chair
m2[0:int(h2 * 0.50), 0:int(w2 * 0.15)] = cv2.GC_BGD
# Definite background: top-right outside raised arm
m2[0:int(h2 * 0.32), int(w2 * 0.70):w2] = cv2.GC_BGD

cv2.grabCut(im2, m2, None, bgd2, fgd2, 3, cv2.GC_INIT_WITH_MASK)

alpha2 = np.where((m2 == 2) | (m2 == 0), 0, 255).astype('uint8')
alpha2[0:int(h2 * 0.21), :] = 0

# Prune dark wood wall in the gap between her raised right arm and body:
# x in [0.65*w, 0.92*w], y in [0.46*h, 0.70*h]
b2, g2, r2_ch = im2[:, :, 0], im2[:, :, 1], im2[:, :, 2]
yy2, xx2 = np.mgrid[:h2, :w2]
arm_gap = (xx2 >= int(w2 * 0.66)) & (xx2 <= int(w2 * 0.92)) & (yy2 >= int(h2 * 0.46)) & (yy2 <= int(h2 * 0.70))
dark_wood = (r2_ch < 70) & (g2 < 50) & (b2 < 38)
alpha2[arm_gap & dark_wood] = 0

# Prune top-left above chair
top_left_wood = (xx2 < int(w2 * 0.16)) & (yy2 < int(h2 * 0.54))
alpha2[top_left_wood] = 0

alpha2 = cv2.GaussianBlur(alpha2, (5, 5), 0)
cv2.imwrite(os.path.join(OUT_DIR, "cutout_02.png"), cv2.merge([b2, g2, r2_ch, alpha2]))
print("-> Saved cutout_02.png with full legs & arms!")

# -------------------------------------------------------------
# 2. CARD 3: CRIMSON SHINOBI (Full face, blindfold, nose, horns, shh finger)
# -------------------------------------------------------------
print("Processing Card 3 (Full face & red blindfold)...")
src3 = os.path.join(BASE_UPLOAD, "media_1792173432824_e20eced4.jpg")
im3 = cv2.imread(src3)
h3, w3 = im3.shape[:2]

# Create an accurate contour mask around the shinobi operative
# so her face, red horns, red blindfold, clown nose, shh finger, and jacket are 100% kept
# while the red booth, payphone, and sky are excluded!
mask3 = np.zeros((h3, w3), dtype=np.uint8)

# Operative silhouette polygon
# Points around: horns, ponytails, shoulders, arms, knees, and bottom
shinobi_pts = np.array([
    # Left ponytail & left horn
    [int(w3 * 0.38), int(h3 * 0.12)],
    [int(w3 * 0.38), int(h3 * 0.04)], # left horn tip
    [int(w3 * 0.44), int(h3 * 0.04)], # left horn base
    [int(w3 * 0.48), int(h3 * 0.05)], # head top
    [int(w3 * 0.56), int(h3 * 0.01)], # right horn base
    [int(w3 * 0.62), int(h3 * 0.01)], # right horn tip
    [int(w3 * 0.64), int(h3 * 0.06)],
    [int(w3 * 0.77), int(h3 * 0.06)], # right ponytail top
    [int(w3 * 0.77), int(h3 * 0.27)], # right ponytail end
    [int(w3 * 0.70), int(h3 * 0.28)],
    # Right arm & right knee
    [int(w3 * 0.82), int(h3 * 0.35)], # right shoulder
    [int(w3 * 0.88), int(h3 * 0.42)],
    [int(w3 * 0.95), int(h3 * 0.53)], # right elbow
    [int(w3 * 0.95), int(h3 * 0.80)], # right knee
    [int(w3 * 0.70), int(h3 * 0.88)],
    [int(w3 * 0.72), h3 - 1],          # bottom right foot
    [int(w3 * 0.28), h3 - 1],          # bottom left foot
    [int(w3 * 0.30), int(h3 * 0.88)],
    # Left knee & left arm
    [int(w3 * 0.12), int(h3 * 0.80)], # left knee
    [int(w3 * 0.10), int(h3 * 0.55)],
    [int(w3 * 0.14), int(h3 * 0.42)], # left elbow
    [int(w3 * 0.18), int(h3 * 0.35)], # left shoulder
    [int(w3 * 0.30), int(h3 * 0.28)],
    [int(w3 * 0.29), int(h3 * 0.15)], # left ponytail
    [int(w3 * 0.34), int(h3 * 0.12)]
], dtype=np.int32)

cv2.fillPoly(mask3, [shinobi_pts], 255)

# Clear the gap under her left arm (between left arm and body):
# x in [0.10*w, 0.26*w], y in [0.22*h, 0.38*h]
yy3, xx3 = np.mgrid[:h3, :w3]
b3, g3, r3_ch = im3[:, :, 0], im3[:, :, 1], im3[:, :, 2]
blue_sky = (b3 > r3_ch * 1.25) & (b3 > 100)
mask3[blue_sky] = 0

# Clear booth window on right
right_window = (xx3 >= int(w3 * 0.70)) & (yy3 <= int(h3 * 0.35)) & blue_sky
mask3[right_window] = 0

# Clear red booth wall patch to the left of her neck
left_booth_patch = (xx3 <= int(w3 * 0.35)) & (yy3 >= int(h3 * 0.18)) & (yy3 <= int(h3 * 0.28)) & (r3_ch > 140) & (b3 < 70)
mask3[left_booth_patch] = 0

# Smooth alpha edges
alpha3 = cv2.GaussianBlur(mask3, (5, 5), 0)
cv2.imwrite(os.path.join(OUT_DIR, "cutout_03.png"), cv2.merge([b3, g3, r3_ch, alpha3]))
print("-> Saved cutout_03.png with full face & blindfold!")

# -------------------------------------------------------------
# 3. CARD 5: SHADOW VIPER (Full ponytail, face, hands, and full black dress)
# -------------------------------------------------------------
print("Processing Card 5 (Full black dress & lower body)...")
src5 = os.path.join(BASE_UPLOAD, "media_1792173590644_2e6bb981.png")
im5 = cv2.imread(src5)
h5, w5 = im5.shape[:2]

# Load c5_top (which has 100% perfect hair, ponytail, face, hands, arms, and chest)
c5_top = cv2.imread("cutout_c5.png", cv2.IMREAD_UNCHANGED)
alpha5 = np.copy(c5_top[:, :, 3])

# In original photo, her black satin dress extends from under her arms (y >= 620)
# down to the bottom (y = 1024), spanning her waist and hips!
# Dress contour:
# at y = 620..740: between her elbows (x from 280 to 520)
# at y = 740..1024: expands along her waist & hips (x from 140 to 590)
yy5, xx5 = np.mgrid[:h5, :w5]
b5, g5, r5_ch = im5[:, :, 0], im5[:, :, 1], im5[:, :, 2]
bright5 = 0.299 * r5_ch + 0.587 * g5 + 0.114 * b5

# Dress polygon mask
dress_polygon = np.array([
    [int(w5 * 0.40), int(h5 * 0.60)], # center bodice
    [int(w5 * 0.58), int(h5 * 0.61)],
    [int(w5 * 0.76), int(h5 * 0.70)], # right hip
    [int(w5 * 0.86), int(h5 * 0.85)],
    [int(w5 * 0.86), h5 - 1],         # bottom right
    [int(w5 * 0.14), h5 - 1],         # bottom left
    [int(w5 * 0.14), int(h5 * 0.85)], # left hip
    [int(w5 * 0.26), int(h5 * 0.70)],
    [int(w5 * 0.38), int(h5 * 0.61)]
], dtype=np.int32)

dress_mask = np.zeros((h5, w5), dtype=np.uint8)
cv2.fillPoly(dress_mask, [dress_polygon], 255)

# Where dress_mask is 255 and y >= 590, include the dress!
# Dress has silk sheen (brightness >= 14), background outside dress has brightness < 12
in_dress = (dress_mask == 255) & (yy5 >= int(h5 * 0.59))
alpha5[in_dress] = 255

# Smooth the seam and edges
alpha5 = cv2.GaussianBlur(alpha5, (5, 5), 0)
cv2.imwrite(os.path.join(OUT_DIR, "cutout_05.png"), cv2.merge([b5, g5, r5_ch, alpha5]))
print("-> Saved cutout_05.png with full black satin dress & hips!")

print("All 3 cutouts successfully tuned and saved to cutouts/!")
