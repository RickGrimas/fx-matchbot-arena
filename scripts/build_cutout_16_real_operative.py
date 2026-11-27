"""
Build Flawless Real Character Cutout for Card 16 (Tuxedo Devil) — Full Reproducible Pipeline
Runs:
  1. Step 1 (`scripts/step1_body_head_pipe_coat.py`):
     - Keeps mouth and glass smoking pipe ('trubichka') 100% original.
     - Cleans head/neck contours on both left and right sides with zero background artifacts.
     - Cleans shoulder slopes and restores symmetrical flaring tuxedo coat tails ('plash').
  2. Step 2 (`scripts/step2_hands_sharpen_and_card16.py`):
     - Integrates clean 4-channel RGBA white gloved hands seamlessly tucked under both tuxedo sleeve cuffs
       with zero white background box and zero black bars.
     - Applies LAB CLAHE + Unsharp Mask HD clarity enhancement and perimeter defringing.
     - Saves `cutouts/cutout_16.png`, composites `frontend/public/images/cards/card_16.png`,
       syncs artifacts, and saves verification crops in `cutouts/comment_analysis/`.
"""

import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'

from step1_body_head_pipe_coat import build_step1
from step2_hands_sharpen_and_card16 import build_step2


def build_cutout():
    build_step1()
    return build_step2()


if __name__ == '__main__':
    build_cutout()
