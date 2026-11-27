import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'

from PIL import Image, ImageDraw

src19 = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792946077522_78dd6e0f.png"
im19 = Image.open(src19).convert("RGBA")
w, h = im19.size

cropped = im19.crop((0, 620, w, h))
cw, ch = cropped.size
scale = 2
scaled = cropped.resize((cw * scale, ch * scale), Image.NEAREST)
draw = ImageDraw.Draw(scaled)
for x in range(0, w + 1, 20):
    sx = x * scale
    color = (255, 0, 0, 200) if x % 60 == 0 else (255, 255, 0, 140)
    draw.line([(sx, 0), (sx, ch * scale)], fill=color, width=1)
    draw.text((sx + 2, 2), str(x), fill=(255, 255, 0, 255))
for y in range(620, h + 1, 20):
    sy = (y - 620) * scale
    color = (255, 0, 0, 200) if y % 60 == 0 else (255, 255, 0, 140)
    draw.line([(0, sy), (cw * scale, sy)], fill=color, width=1)
    draw.text((2, sy + 2), str(y), fill=(255, 255, 0, 255))

scaled.save("cutouts/inspect_17_18_19/fine19_lower.png")
print("Saved fine19_lower.png")
