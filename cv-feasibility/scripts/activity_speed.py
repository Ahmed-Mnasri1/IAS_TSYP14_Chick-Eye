"""Time a zone activity index (dense optical flow at reduced resolution) on CPU."""

import sys, time, cv2, numpy as np

a = cv2.cvtColor(cv2.imread(sys.argv[1]), cv2.COLOR_BGR2GRAY)
b = cv2.cvtColor(cv2.imread(sys.argv[2]), cv2.COLOR_BGR2GRAY)
for w in (480, 960):
    h = int(w * a.shape[0] / a.shape[1])
    A, B = cv2.resize(a, (w, h)), cv2.resize(b, (w, h))
    t0 = time.perf_counter()
    n = 30
    for _ in range(n):
        flow = cv2.calcOpticalFlowFarneback(A, B, None, 0.5, 3, 15, 3, 5, 1.2, 0)
    ms = (time.perf_counter() - t0) / n * 1000
    mag = np.linalg.norm(flow, axis=2)
    zones = [z.mean() for z in np.array_split(mag, 3, axis=1)]  # 3 vertical zones
    print(
        f"{w}px: {ms:.1f} ms/frame-pair -> {1000/ms:.0f} fps; zone activity (px/frame-pair): {[round(z,2) for z in zones]}"
    )
t0 = time.perf_counter()
for _ in range(100):
    d = cv2.absdiff(cv2.resize(a, (480, 270)), cv2.resize(b, (480, 270))).mean()
print(
    f"frame-difference index: {(time.perf_counter()-t0)*10:.2f} ms/pair, value={d:.2f}"
)
