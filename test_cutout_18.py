import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

src18 = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792946067696_a8d39b87.png"
im18 = Image.open(src18).convert("RGBA")
w, h = im18.size
rgb = np.array(im18)[:, :, :3]
rgb_f = rgb.astype(np.float32)

# ==============================================================================
# 1. cutouts/decor_18_moon.png
# ==============================================================================
y_grid, x_grid = np.mgrid[0:h, 0:w].astype(np.float32)
cx, cy = 111.5, 413.5
dist = np.sqrt((x_grid - cx)**2 + (y_grid - cy)**2)

disk_alpha = np.clip((88.5 - dist) / 2.2, 0.0, 1.0)
glow_alpha = np.clip((126.0 - dist) / 38.0, 0.0, 1.0) ** 1.8 * 0.65
moon_alpha = np.clip(np.maximum(disk_alpha, glow_alpha) * 255.0, 0, 255).astype(np.uint8)

pil_moon_rgb = Image.fromarray(rgb, "RGB").filter(ImageFilter.UnsharpMask(radius=1.2, percent=125, threshold=2))
moon_rgb_arr = np.array(pil_moon_rgb, dtype=np.float32)
glow_blend = np.clip((dist - 86.5) / 8.0, 0.0, 1.0)[:, :, None]
lunar_glow_color = np.array([[[225.0, 236.0, 255.0]]], dtype=np.float32)
moon_rgb_clean = np.clip(moon_rgb_arr * (1.0 - glow_blend) + lunar_glow_color * glow_blend, 0, 255).astype(np.uint8)

moon_rgba = np.dstack([moon_rgb_clean, moon_alpha])
Image.fromarray(moon_rgba, "RGBA").save("cutouts/decor_18_moon.png")

# ==============================================================================
# 2. cutouts/decor_18_katana.png
# ==============================================================================
katana_poly_im = Image.new("L", (w, h), 0)
draw_kat = ImageDraw.Draw(katana_poly_im)

hilt_poly = [
    (3, 578), (11, 569), (24, 569), (32, 573),
    (79, 718), (47, 728), (2, 588)
]
draw_kat.polygon(hilt_poly, fill=255)

tsuba_poly = [
    (36, 738), (42, 728), (64, 720), (92, 713), (105, 714), (106, 722),
    (89, 732), (55, 742), (38, 743)
]
draw_kat.polygon(tsuba_poly, fill=255)

blade_poly = [
    (52, 736), (82, 727),
    (174, 1024), (136, 1024)
]
draw_kat.polygon(blade_poly, fill=255)

kat_mask = np.array(katana_poly_im, dtype=np.float32)
kat_mask_blur = cv2.GaussianBlur(kat_mask, (3, 3), 0.8)

kat_rgb = rgb.copy().astype(np.float32)
kat_rgb = np.clip(kat_rgb * 1.28 + 10.0, 0, 255).astype(np.uint8)
kat_rgba = np.dstack([kat_rgb, np.clip(kat_mask_blur, 0, 255).astype(np.uint8)])
Image.fromarray(kat_rgba, "RGBA").save("cutouts/decor_18_katana.png")

# ==============================================================================
# 3. cutouts/cutout_18.png (Moonlight Ronin Warrior)
# ==============================================================================
alpha_is = np.array(Image.open("cutouts/inspect_17_18_19/alpha_18_isnet-general-use.png").convert("L"), dtype=np.float32)
alpha_u2 = np.array(Image.open("cutouts/inspect_17_18_19/alpha_18_u2net.png").convert("L"), dtype=np.float32)

alpha_upper = np.clip((alpha_is - 28.0) * (255.0 / 165.0), 0, 255)

ronin_core_im = Image.new("L", (w, h), 0)
draw_ronin = ImageDraw.Draw(ronin_core_im)

torso_belt_poly = [
    (360, 410), (435, 425), (445, 460), (495, 480),
    (535, 550), (545, 595), (500, 600), (465, 575),
    (455, 635), (470, 645), (472, 705), (465, 715),
    (310, 710), (308, 638), (320, 625), (300, 575), (245, 565), (265, 490), (335, 425)
]
draw_ronin.polygon(torso_belt_poly, fill=255)

# Left coat tail + flying strap + Right leg (viewer's left leg)
left_tail_leg_poly = [
    (315, 700), (400, 700),
    (392, 835),
    (355, 920),
    (342, 955),
    (326, 995),
    (318, 1024),
    (234, 1024),
    (242, 980),
    (256, 935),
    (270, 895),
    (208, 895), # full left coat tail tip!
    (246, 845),
    (184, 847),
    (184, 837),
    (240, 830),
    (252, 822),
    (298, 760),
    (312, 725)
]
draw_ronin.polygon(left_tail_leg_poly, fill=255)

# Right coat tail + Left leg (viewer's right leg)
right_tail_leg_poly = [
    (390, 700), (462, 700),
    (468, 735),
    (482, 765),
    (496, 825),
    (512, 895),
    (480, 902),
    (484, 928),
    (470, 932),
    (480, 948),
    (468, 985),
    (460, 1024),
    (395, 1024),
    (395, 975),
    (399, 915),
    (392, 835)
]
draw_ronin.polygon(right_tail_leg_poly, fill=255)

ronin_core = np.array(ronin_core_im, dtype=np.float32)
ronin_core_blur = cv2.GaussianBlur(ronin_core, (3, 3), 0.8)

# Exclude the background gap between his legs AND anything outside the lower coat-tails/legs
leg_gap_im = Image.new("L", (w, h), 0)
draw_gap = ImageDraw.Draw(leg_gap_im)
leg_gap_poly = [
    (391, 848),
    (397, 915),
    (394, 975),
    (394, 1024),
    (320, 1024),
    (328, 995),
    (344, 955),
    (357, 920)
]
draw_gap.polygon(leg_gap_poly, fill=255)
leg_gap_blur = cv2.GaussianBlur(np.array(leg_gap_im, dtype=np.float32), (3, 3), 0.8)

# For y > 695, use the crisp ronin_core_blur directly so there are zero semi-transparent rembg smudges on the lower coat/legs!
blend_y = np.clip((y_grid - 680.0) / 25.0, 0.0, 1.0)
alpha_combined_top = np.maximum(alpha_upper, ronin_core_blur)
alpha_18 = alpha_combined_top * (1.0 - blend_y) + ronin_core_blur * blend_y
alpha_18 = alpha_18 * (1.0 - leg_gap_blur / 255.0)

alpha_18_u8 = np.clip(alpha_18, 0, 255).astype(np.uint8)

# Apply HD sharpening (CLAHE + UnsharpMask) to cutout_18.png
lab18 = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
l18, a18, b18 = cv2.split(lab18)
clahe18 = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
l18_clahe = clahe18.apply(l18)
l18_enh = cv2.addWeighted(l18_clahe, 0.55, l18, 0.45, 0)
lab18_enh = cv2.merge([l18_enh, a18, b18])
rgb18_enh = cv2.cvtColor(lab18_enh, cv2.COLOR_LAB2RGB)
pil18_sharp = Image.fromarray(rgb18_enh, "RGB").filter(ImageFilter.UnsharpMask(radius=1.4, percent=135, threshold=2))

out18_rgba = np.dstack([np.array(pil18_sharp), alpha_18_u8])
out18_im = Image.fromarray(out18_rgba, "RGBA")
out18_im.save("cutouts/cutout_18.png")

mag18 = Image.new("RGBA", (w, h), (255, 0, 255, 255))
Image.alpha_composite(mag18, out18_im).save("cutouts/inspect_17_18_19/test18_v3_mag.png")

print("Card 18 v3 saved!")
