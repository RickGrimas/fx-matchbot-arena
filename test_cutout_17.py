import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

src17 = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792946056102_c3affa47.png"
im17 = Image.open(src17).convert("RGBA")
w, h = im17.size
rgb = np.array(im17)[:, :, :3]

# Load rembg masks
alpha_is = np.array(Image.open("cutouts/inspect_17_18_19/alpha_17_isnet-general-use.png").convert("L"), dtype=np.float32)
alpha_u2 = np.array(Image.open("cutouts/inspect_17_18_19/alpha_17_u2net.png").convert("L"), dtype=np.float32)

# Base alpha from max of isnet and u2net, tightened so dark background halos disappear
alpha_base = np.maximum(alpha_is, alpha_u2)
alpha_base = np.clip((alpha_base - 45.0) * (255.0 / 145.0), 0, 255)

# 1. Guaranteed core interior polygon (male operative torso, helmet, rifle, pants, hand, back rifle)
core_poly_im = Image.new("L", (w, h), 0)
draw_core = ImageDraw.Draw(core_poly_im)

# Main body + pants + rifle core (tight to his real shirt/shoulder/helmet silhouette)
body_core = [
    (210, 195), (305, 195), (328, 250), (318, 340),
    (360, 358), (430, 378), (475, 450), (485, 520), (470, 580),
    (448, 630), (455, 675), (465, 718), (511, 735),
    (511, 860), (490, 960), (480, 1023),
    (112, 1023), (120, 950), (132, 860), (144, 780), (138, 718),
    (160, 665), (155, 600), (155, 480), (190, 422), (225, 392), (242, 375), (240, 340)
]
draw_core.polygon(body_core, fill=255)

# Right gloved hand + rifle buttstock + forearm/sleeve cuff on the left
# Carefully traces his dark leather glove knuckles/thumb at x=22..75, y=622..640 and his forearm at x=75..140, y=602..622
hand_stock_poly = [
    (165, 594),
    (140, 598),
    (122, 601),
    (102, 608),
    (82, 616),
    (60, 622),
    (40, 623),
    (26, 627),
    (16, 638),
    (8, 655),
    (3, 678),
    (1, 705),
    (1, 733),
    (14, 730),
    (28, 722),
    (42, 716),
    (55, 725),
    (72, 724),
    (83, 730),
    (93, 712),
    (102, 700),
    (138, 718),
    (165, 680)
]
draw_core.polygon(hand_stock_poly, fill=255)

# Scope and receiver bridge
scope_poly = [
    (142, 578), (220, 566), (250, 572), (288, 590), (285, 625), (255, 655), (142, 620)
]
draw_core.polygon(scope_poly, fill=255)

core_mask = np.array(core_poly_im, dtype=np.float32)
core_mask_blur = cv2.GaussianBlur(core_mask, (5, 5), 1.2)

alpha = np.maximum(alpha_base, core_mask_blur)

# 2. Exclusion polygon for the girl on the left, neck shadow halo, AND stray right-edge arm triangle
excl_im = Image.new("L", (w, h), 0)
draw_excl = ImageDraw.Draw(excl_im)

# Girl upper (above hand/sleeve - covers all of x=0..146 down to the exact top edge of his glove/forearm!)
girl_upper = [
    (0, 0), (146, 0), (146, 575),
    (140, 596), (122, 599), (102, 606), (82, 614),
    (60, 620), (40, 621), (25, 625), (15, 636),
    (7, 653), (2, 676), (0, 685)
]
draw_excl.polygon(girl_upper, fill=255)

# Neck/collar dark smoke halo under chin on the left (x=140..242, y=348..420)
neck_halo = [
    (140, 345), (204, 355), (238, 352), (242, 372), (222, 390), (186, 422), (140, 422)
]
draw_excl.polygon(neck_halo, fill=255)

# Girl lower (below hand/stock and left of male operative's right leg)
girl_lower = [
    (0, 735),
    (14, 732),
    (28, 723),
    (42, 717),
    (55, 726),
    (72, 725),
    (84, 731),
    (94, 713),
    (102, 701),
    (128, 715),
    (134, 745),
    (139, 795),
    (130, 845),
    (120, 910),
    (112, 975),
    (108, 1024),
    (0, 1024)
]
draw_excl.polygon(girl_lower, fill=255)

# Stray arm on the right edge (x > 445, y = 540..728)
right_stray = [
    (512, 540),
    (492, 570),
    (478, 592),
    (465, 612),
    (453, 632),
    (445, 640),
    (458, 650),
    (466, 672),
    (464, 705),
    (475, 718),
    (512, 728)
]
draw_excl.polygon(right_stray, fill=255)

excl_mask = np.array(excl_im, dtype=np.float32)
excl_mask_blur = cv2.GaussianBlur(excl_mask, (5, 5), 1.2)

alpha = alpha * (1.0 - excl_mask_blur / 255.0)

# Smooth bottom smoke fade AND subtle left-pants/right-edge lower vignette
y_coords = np.arange(h, dtype=np.float32)[:, None]
x_coords = np.arange(w, dtype=np.float32)[None, :]

bot_fade = np.clip((1018.0 - y_coords) / 75.0, 0.0, 1.0)
left_leg_edge = 140.0 - (y_coords - 750.0) * (25.0 / 274.0)
left_smoke_fade = np.where(y_coords > 740, np.clip((x_coords - left_leg_edge) / 18.0, 0.0, 1.0), 1.0)
right_smoke_fade = np.where(y_coords > 800, np.clip((508.0 - x_coords) / 28.0, 0.0, 1.0), 1.0)

alpha = alpha * bot_fade * left_smoke_fade * right_smoke_fade
alpha_u8 = np.clip(alpha, 0, 255).astype(np.uint8)

# Color & HD Enhancement for Card 17:
lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
l_chan, a_chan, b_chan = cv2.split(lab)
clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
l_clahe = clahe.apply(l_chan)
l_enh = cv2.addWeighted(l_clahe, 0.65, l_chan, 0.35, 0).astype(np.float32)

lum = l_enh / 255.0
mid_weight = np.sin(np.clip(lum, 0, 1) * np.pi)
shadow_weight = np.clip(1.0 - lum * 1.4, 0, 1) * np.clip(lum * 4.0, 0, 1)

r_graded = np.clip(l_enh + mid_weight * 8.0 + shadow_weight * 6.0, 0, 255)
g_graded = np.clip(l_enh - mid_weight * 5.0 - shadow_weight * 6.0, 0, 255)
b_graded = np.clip(l_enh + mid_weight * 20.0 + shadow_weight * 16.0, 0, 255)

rgb_graded = np.dstack([r_graded, g_graded, b_graded]).astype(np.uint8)
pil_rgb = Image.fromarray(rgb_graded, "RGB")
pil_sharp = pil_rgb.filter(ImageFilter.UnsharpMask(radius=1.5, percent=135, threshold=2))
rgb_final = np.array(pil_sharp)

out_rgba = np.dstack([rgb_final, alpha_u8])
out_im = Image.fromarray(out_rgba, "RGBA")
out_im.save("cutouts/cutout_17.png")

mag = Image.new("RGBA", (w, h), (255, 0, 255, 255))
Image.alpha_composite(mag, out_im).save("cutouts/inspect_17_18_19/test17_v3_mag.png")

print("Card 17 v3 saved!")
