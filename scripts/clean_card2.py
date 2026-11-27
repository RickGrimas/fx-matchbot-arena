import cv2
import numpy as np

im2 = cv2.imread("scripts/card2_refined.png", cv2.IMREAD_UNCHANGED)
h, w, _ = im2.shape
alpha = im2[:, :, 3].copy()

# 1. Clear under her raised right elbow (area x > 470 and y > 470):
# Her elbow tip is at approximately x=560, y=460.
# Everything below her elbow (y > 470) on the right side (x > 470) is wooden wall!
# Notice her thigh on the right reaches up to y=780, x=580.
# Let's inspect the contour of her right thigh:
# Her hip/thigh is at y >= 750, x <= 585.
# Between y=470 and y=730, there is NO body on the right side (x > 380)!
# Let's check:
alpha[460:730, 420:w] = 0

# 2. Area outside her raised arm on the far right:
alpha[0:360, 530:w] = 0
alpha[360:460, 560:w] = 0

# 3. Gap between her neck/chest and raised forearm:
# Let's define the triangle/polygon of the gap:
# Top: near glove/ear (x=335, y=365)
# Forearm inner edge goes down to (x=410, y=475)
# Chest top edge goes left to (x=350, y=500)
# Shoulder/neck edge goes up to (x=305, y=440) -> (x=335, y=365)
gap_poly = np.array([
    [335, 360],
    [355, 360],
    [415, 465],
    [400, 480],
    [345, 495],
    [310, 440],
    [325, 390]
], dtype=np.int32)
cv2.fillPoly(alpha, [gap_poly], 0)

# 4. Far left background (outside the chair):
# Left edge of chair starts at x=120
alpha[0:580, 0:130] = 0
alpha[580:h, 0:120] = 0

# 5. Background between her left arm (resting on chair) and chair back:
# Her left hand is at x=170..250, y=560..680.
# Above that hand (y < 550, x < 200) is empty space:
alpha[0:550, 0:200] = 0

# Let's check the bottom right under her hip:
# The image ends at y=1024.

# Let's save and inspect:
im2[:, :, 3] = alpha
cv2.imwrite("scripts/card2_cleaned_alpha.png", im2)
print("Saved scripts/card2_cleaned_alpha.png")
