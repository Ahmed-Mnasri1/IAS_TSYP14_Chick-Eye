"""Build assets/twin_data.js from the MVBroTrack sample-1 ground-plane tracks.

Positions are sampled at 5 Hz and mapped to a pen centred on the origin (x along the
house, z across it). Units follow the dataset's ground plane; the video only shows
relative activity, so no metric claim depends on the scale.
"""
import csv, json, math, statistics, sys
src, out = sys.argv[1], sys.argv[2]
S = 0.0125                      # dataset units -> scene units
CX, CY = 680.0, 260.0
STEP = 5                        # 25 fps -> 5 Hz
tracks = {}
for r in csv.reader(open(src)):
    f, i, x, y = int(float(r[0])), int(float(r[1])), float(r[2]), float(r[3])
    if f % STEP == 0:
        tracks.setdefault(i, {})[f // STEP] = (round((x - CX) * S, 3), round((y - CY) * S, 3))
n = max(max(t) for t in tracks.values()) + 1
birds, path = [], {}
for i, t in sorted(tracks.items()):
    pts, last = [], None
    for k in range(n):
        last = t.get(k, last) or next(iter(t.values()))
        pts.append(last)
    birds.append({"id": i, "p": [c for p in pts for c in p]})
    path[i] = sum(math.dist(pts[k], pts[k + 1]) for k in range(n - 1))
med = statistics.median(path.values())
central = [i for i in path if abs(tracks[i][min(tracks[i])][0]) < 3.2 and abs(tracks[i][min(tracks[i])][1]) < 1.6]
pick = min(central, key=lambda i: path[i])
info = {"samples": n, "hz": 25 / STEP, "birds": len(birds), "pick": pick,
        "pick_path": round(path[pick], 3), "median_path": round(med, 3),
        "activity_vs_flock_pct": round(100 * (path[pick] / med - 1))}
print(json.dumps(info))
open(out, "w").write("window.TWIN = " + json.dumps({"info": info, "birds": birds}, separators=(",", ":")) + ";\n")
