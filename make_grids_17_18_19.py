import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'

from PIL import Image, ImageDraw
import numpy as np

src17 = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792946056102_c3affa47.png"
src18 = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792946067696_a8d39b87.png"
src19 = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792946077522_78dd6e0f.png"

def save_grid(src_path, out_path, step=50):
    im = Image.open(src_path).convert("RGBA")
    w, h = im.size
    draw = ImageDraw.Draw(im)
    for x in range(0, w, step):
        color = (255, 0, 0, 180) if x % 100 == 0 else (0, 255, 255, 120)
        draw.line([(x, 0), (x, h)], fill=color, width=1)
        draw.text((x+2, 5), str(x), fill=(255, 255, 0, 255))
        draw.text((x+2, h//2), str(x), fill=(255, 255, 0, 255))
    for y in range(0, h, step):
        color = (255, 0, 0, 180) if y % 100 == 0 else (0, 255, 255, 120)
        draw.line([(0, y), (w, y)], fill=color, width=1)
        draw.text((5, y+2), str(y), fill=(255, 255, 0, 255))
        draw.text((w-40, y+2), str(y), fill=(255, 255, 0, 255))
    im.save(out_path)

save_grid(src17, "cutouts/inspect_17_18_19/grid_17.png", 40)
save_grid(src18, "cutouts/inspect_17_18_19/grid_18.png", 40)
save_grid(src19, "cutouts/inspect_17_18_19/grid_19.png", 40)

# Also save zoomed crops for Card 17 left side (x=0..220, y=420..1024) and right side (x=380..512, y=500..850)
im17 = Image.open(src17).convert("RGBA")
im17_grid = Image.open("cutouts/inspect_17_18_19/grid_17.png")
im17_grid.crop((0, 420, 240, 1024)).resize((480, 1208), Image.NEAREST).save("cutouts/inspect_17_18_19/zoom17_left.png")
im17_grid.crop((350, 500, 512, 850)).resize((324, 700), Image.NEAREST).save("cutouts/inspect_17_18_19/zoom17_right.png")

print("Grids and zooms saved!")
