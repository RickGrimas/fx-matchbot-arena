import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

src19 = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792946077522_78dd6e0f.png"
im19 = Image.open(src19).convert("RGBA")
w, h = im19.size
rgb = np.array(im19)[:, :, :3]
rgb_f = rgb.astype(np.float32)

# Load rembg helmet/tie mask
alpha_is = np.array(Image.open("cutouts/inspect_17_18_19/alpha_19_isnet-general-use.png").convert("L"), dtype=np.float32)
alpha_u2 = np.array(Image.open("cutouts/inspect_17_18_19/alpha_19_u2net.png").convert("L"), dtype=np.float32)

# Tighten helmet mask so the dome/visor/side-bolts are 100% razor-sharp against the wall
alpha_helmet = np.clip((np.maximum(alpha_is, alpha_u2) - 40.0) * (255.0 / 150.0), 0, 255)

# ==============================================================================
# 1. Pure Character-Only Mask (cutouts/cutout_19_char_only.png)
# ==============================================================================
char_poly_im = Image.new("L", (w, h), 0)
draw_char = ImageDraw.Draw(char_poly_im)

char_body_poly = [
    # Neck / collar under helmet
    (234, 370), (336, 355),
    # Right shoulder & sleeve (viewer's right) - tight to white fabric!
    (341, 366), (349, 384), (358, 398), (376, 407), (410, 419), (434, 423),
    (466, 436), (492, 448), (511, 460),
    # Viewer's right edge down to forearm/glove
    (511, 616), (499, 617), (496, 636), (484, 668), (470, 690), (458, 725),
    (462, 750), (485, 775), (508, 808), (511, 860), (511, 1023),
    # Bottom right knee pad to center-right leg inner edge
    (392, 1023), (382, 965), (372, 920), (345, 898), (305, 896),
    # Crotch bottom edge of jeans (y=896)
    (205, 896),
    # Viewer's left inner thigh down to bottom-left boot/knee pad
    (165, 902), (125, 922), (112, 965), (105, 1023), (0, 1023),
    # Viewer's left outer thigh up to hip/pistol
    (0, 778), (38, 760), (88, 745),
    # Left glove & pistol grip (viewer's left)
    (95, 720), (80, 695), (60, 690), (38, 682), (32, 650), (40, 638),
    # Forearm & elbow (viewer's left)
    (20, 622), (0, 608),
    # Viewer's left sleeve top edge up to collar - tight to white fabric!
    (0, 478), (24, 472), (47, 458), (70, 447), (96, 440), (125, 427),
    (155, 417), (186, 417), (206, 404), (225, 398), (235, 383)
]
draw_char.polygon(char_body_poly, fill=255)

# Cut out the two triangle gaps between his torso and arms where the leather armchair shows through!
gap_left_poly = [
    (0, 518), (30, 535), (65, 560), (112, 566), (138, 560),
    (150, 588), (156, 648), (118, 632), (82, 598), (40, 574), (0, 548)
]
draw_char.polygon(gap_left_poly, fill=0)

gap_right_poly = [
    (511, 534), (480, 540), (445, 540), (432, 580), (422, 642),
    (452, 604), (485, 582), (511, 570)
]
draw_char.polygon(gap_right_poly, fill=0)

char_mask = np.array(char_poly_im, dtype=np.float32)
char_mask_blur = cv2.GaussianBlur(char_mask, (5, 5), 1.0)
alpha_char_only = np.maximum(alpha_helmet, char_mask_blur)

# ==============================================================================
# 2. Primary Royal Tufted Throne + Boss Mask (cutouts/cutout_19.png)
# ==============================================================================
throne_poly_im = Image.new("L", (w, h), 0)
draw_throne = ImageDraw.Draw(throne_poly_im)

throne_contour = [
    (0, 340),
    (8, 305),
    (16, 280),
    (28, 266),
    (46, 255),
    (75, 250),
    (105, 252),
    (118, 255),
    (145, 248),
    (175, 248),
    (195, 252),
    (215, 240),
    (295, 240),
    (344, 246),
    (370, 245),
    (395, 246),
    (418, 246),
    (435, 250),
    (462, 246),
    (488, 249),
    (504, 256),
    (511, 265),
    (511, 1023),
    (0, 1023)
]
draw_throne.polygon(throne_contour, fill=255)
throne_mask = np.array(throne_poly_im, dtype=np.float32)
throne_mask_blur = cv2.GaussianBlur(throne_mask, (7, 7), 1.6)

alpha_throne_boss = np.maximum(alpha_helmet, throne_mask_blur)

y_grid, x_grid = np.mgrid[0:h, 0:w].astype(np.float32)

left_vignette = np.clip(x_grid / 36.0, 0.0, 1.0) ** 0.85
right_vignette = np.clip((511.0 - x_grid) / 36.0, 0.0, 1.0) ** 0.85
throne_bottom_fade = np.clip((975.0 - y_grid) / 65.0, 0.0, 1.0)

throne_vignetted = alpha_throne_boss * left_vignette * right_vignette * throne_bottom_fade
char_preserve = alpha_char_only * np.clip((1023.0 - y_grid) / 6.0, 0.0, 1.0)

alpha_19_final = np.maximum(throne_vignetted, char_preserve)
alpha_19_u8 = np.clip(alpha_19_final, 0, 255).astype(np.uint8)
alpha_char_u8 = np.clip(char_preserve, 0, 255).astype(np.uint8)

# ==============================================================================
# 3. Color Grading & HD Enhancement for Card 19
# ==============================================================================
lab19 = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
l19, a19, b19 = cv2.split(lab19)
clahe19 = cv2.createCLAHE(clipLimit=2.1, tileGridSize=(8, 8))
l19_clahe = clahe19.apply(l19)
l19_enh = cv2.addWeighted(l19_clahe, 0.58, l19, 0.42, 0)
lab19_enh = cv2.merge([l19_enh, a19, b19])
rgb19_enh = cv2.cvtColor(lab19_enh, cv2.COLOR_LAB2RGB).astype(np.float32)

is_throne_raw = np.clip((alpha_throne_boss - alpha_char_only) / 255.0, 0.0, 1.0)
is_throne_smooth = cv2.GaussianBlur(is_throne_raw, (15, 15), 4.0)[:, :, None]

throne_r = np.clip(rgb19_enh[:, :, 0] * 0.95 + 6.0, 0, 255)
throne_g = np.clip(rgb19_enh[:, :, 1] * 0.78, 0, 255)
throne_b = np.clip(rgb19_enh[:, :, 2] * 1.15 + 22.0, 0, 255)
throne_graded = np.dstack([throne_r, throne_g, throne_b])

rgb19_graded = np.clip(rgb19_enh * (1.0 - is_throne_smooth * 0.65) + throne_graded * (is_throne_smooth * 0.65), 0, 255).astype(np.uint8)

pil19_sharp = Image.fromarray(rgb19_graded, "RGB").filter(ImageFilter.UnsharpMask(radius=1.4, percent=135, threshold=2))
rgb19_final = np.array(pil19_sharp)

pil19_char_sharp = Image.fromarray(rgb19_enh.astype(np.uint8), "RGB").filter(ImageFilter.UnsharpMask(radius=1.4, percent=135, threshold=2))
rgb19_char_final = np.array(pil19_char_sharp)

out19_rgba = np.dstack([rgb19_final, alpha_19_u8])
out19_im = Image.fromarray(out19_rgba, "RGBA")
out19_im.save("cutouts/cutout_19.png")

out19_char_rgba = np.dstack([rgb19_char_final, alpha_char_u8])
out19_char_im = Image.fromarray(out19_char_rgba, "RGBA")
out19_char_im.save("cutouts/cutout_19_char_only.png")

print("Card 19 v4 saved!")
