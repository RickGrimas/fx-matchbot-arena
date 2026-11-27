import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'

from PIL import Image
import numpy as np
import rembg

src17 = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792946056102_c3affa47.png"
src18 = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792946067696_a8d39b87.png"
src19 = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8/.user_uploaded/media_1792946077522_78dd6e0f.png"

os.makedirs("cutouts/inspect_17_18_19", exist_ok=True)

for idx, path in [(17, src17), (18, src18), (19, src19)]:
    im = Image.open(path).convert("RGBA")
    print(f"Source {idx}: size={im.size}, mode={im.mode}")

# Check available sessions
for model_name in ["isnet-general-use", "u2net", "u2net_human_seg"]:
    try:
        sess = rembg.new_session(model_name)
        print(f"Loaded {model_name}")
        for idx, path in [(17, src17), (18, src18), (19, src19)]:
            im = Image.open(path).convert("RGBA")
            out = rembg.remove(im, session=sess)
            alpha = out.split()[3]
            alpha.save(f"cutouts/inspect_17_18_19/alpha_{idx}_{model_name}.png")
            # Save magenta composite for quick visual inspection
            mag = Image.new("RGBA", im.size, (255, 0, 255, 255))
            comp = Image.alpha_composite(mag, out)
            comp.save(f"cutouts/inspect_17_18_19/mag_{idx}_{model_name}.png")
    except Exception as e:
        print(f"Error with {model_name}: {e}")

print("Done initial rembg passes!")
