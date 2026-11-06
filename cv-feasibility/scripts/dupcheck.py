"""Near-duplicate check between PIO train and val images (difference hash, 256 bits).

Usage: python dupcheck.py <pio_data_dir> <out_dir>   (writes <out_dir>/val_clean.txt)
"""

import sys, os, glob
import numpy as np, cv2

D = sys.argv[1]


def dhash(p, s=16):
    g = cv2.imread(p, cv2.IMREAD_GRAYSCALE)
    g = cv2.resize(g, (s + 1, s), interpolation=cv2.INTER_AREA)
    return (g[:, 1:] > g[:, :-1]).flatten()


tr = sorted(glob.glob(os.path.join(D, "images/train/*.jpg")))
va = sorted(glob.glob(os.path.join(D, "images/val/*.jpg")))
H = np.array([dhash(p) for p in tr])
V = np.array([dhash(p) for p in va])
dist = (V[:, None, :] != H[None, :, :]).sum(-1).min(1)
for th in (10, 20, 30):
    print(
        f"val images with a train image within Hamming {th}/256: {(dist <= th).sum()} / {len(va)} ({100*(dist<=th).mean():.0f}%)"
    )
print("median nearest distance:", int(np.median(dist)))
# Write a "clean" validation list: val images with no train image within Hamming 30
out = os.path.join(sys.argv[2], "val_clean.txt")
with open(out, "w") as f:
    for p, d in zip(va, dist):
        if d > 30:
            f.write(os.path.abspath(p).replace("\\", "/") + "\n")
print("clean val list:", out, int((dist > 30).sum()), "images")
