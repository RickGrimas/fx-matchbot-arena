import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'

from PIL import Image, ImageDraw
import numpy as np

src17 = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792946056102_c3affa47.png"
src18 = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792946067696_a8d39b87.png"
src19 = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792946077522_78dd6e0f.png"

def save_fine_grid(src_path, crop_box, out_path, step=10, scale=2):
    im = Image.open(src_path).convert("RGBA")
    x0, y0, x1, y1 = crop_box
    cropped = im.crop(crop_box)
    cw, ch = cropped.size
    scaled = cropped.resize((cw * scale, ch * scale), Image.NEAREST)
    draw = ImageDraw.Draw(scaled)
    for x in range(x0, x1 + 1, step):
        sx = (x - x0) * scale
        color = (255, 0, 0, 200) if x % 50 == 0 else ((255, 255, 0, 150) if x % 20 == 0 else (0, 255, 255, 100))
        draw.line([(sx, 0), (sx, ch * scale)], fill=color, width=1)
        if x % 20 == 0:
            draw.text((sx + 2, 2), str(x), fill=(255, 255, 0, 255))
            draw.text((sx + 2, ch * scale - 15), str(x), fill=(255, 255, 0, 255))
    for y in range(y0, y1 + 1, step):
        sy = (y - y0) * scale
        color = (255, 0, 0, 200) if y % 50 == 0 else ((255, 255, 0, 150) if y % 20 == 0 else (0, 255, 255, 100))
        draw.line([(0, sy), (cw * scale, sy)], fill=color, width=1)
        if y % 20 == 0:
            draw.text((2, sy + 2), str(y), fill=(255, 255, 0, 255))
            draw.text((cw * scale - 30, sy + 2), str(y), fill=(255, 255, 0, 255))
    scaled.save(out_path)

# Card 17 zooms
save_fine_grid(src17, (0, 560, 240, 760), "cutouts/inspect_17_18_19/fine17_hand_rifle.png", step=10, scale=3)
save_fine_grid(src17, (80, 720, 240, 1024), "cutouts/inspect_17_18_19/fine17_left_pants.png", step=10, scale=2)
save_fine_grid(src17, (420, 560, 512, 740), "cutouts/inspect_17_18_19/fine17_right_edge.png", step=10, scale=3)

# Card 18 zooms
save_fine_grid(src18, (180, 620, 540, 1024), "cutouts/inspect_17_18_19/fine18_lower_body.png", step=20, scale=2)
save_fine_grid(src18, (0, 540, 200, 1024), "cutouts/inspect_17_18_19/fine18_katana.png", step=10, scale=2)

# Card 19 zooms
save_fine_grid(src19, (0, 200, 512, 340), "cutouts/inspect_17_18_19/fine19_throne_top.png", step=10, scale=2)
save_fine_grid(src19, (0, 340, 512, 660), "cutouts/inspect_17_18_19/fine19_shirt_arms.png", step=20, scale=2)

print("Fine grids saved!")
