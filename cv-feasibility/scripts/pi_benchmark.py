"""Time the detector on a Raspberry Pi (or any CPU box) and check it fits in memory and stays cool.

Measures, per image size: frame decode time, detection (or detection + ByteTrack) time, frames per
second, peak RAM of this process, free RAM, CPU temperature and Pi throttling flags.

Usage (on the Pi, from cv-feasibility/):
  python scripts/pi_benchmark.py model/yolo11n_multisource.pt <video_or_image_dir> results/pi4_benchmark \
         --imgsz 640 480 320 --ncnn --track --n 60

  --ncnn    export the .pt to NCNN once per image size (fastest CPU format on ARM) and time that
  --track   time detection + ByteTrack, i.e. what video_demo.py runs, instead of detection only
  --pt      also time the plain PyTorch .pt at the first image size (slow; for comparison)
  --max-temp 75 --resume-temp 65
            temperature guard (default): pause between frames at 75 °C, resume at 65 °C.
            Safe for a Pi without a fan; the pauses are excluded from the timings.

Output: <out_dir>/benchmark.json and a table on screen.
"""

import argparse, glob, json, os, platform, statistics, subprocess, time
try:
    import resource          # Unix only; peak RAM is reported as None on Windows
except ImportError:
    resource = None
import cv2
from ultralytics import YOLO


def read_text(path):
    try:
        return open(path).read().strip()
    except OSError:
        return ""


def cpu_temp_c():
    t = read_text("/sys/class/thermal/thermal_zone0/temp")
    return round(int(t) / 1000, 1) if t else None


def throttled():
    """Pi firmware flags: 0x0 = never throttled. Bit 0 under-voltage now, bit 2 throttled now,
    bit 16 under-voltage has occurred, bit 18 throttling has occurred."""
    try:
        return subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True).stdout.strip()
    except OSError:
        return "vcgencmd not available"


def mem_mb():
    info = {}
    for line in read_text("/proc/meminfo").splitlines():
        k, v = line.split(":", 1)
        info[k] = int(v.split()[0]) // 1024
    return info.get("MemTotal"), info.get("MemAvailable")


def peak_rss_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024 if resource else None


def frames(source, n, sample_fps=5):
    """Yield (frame, decode_ms) for up to n frames from a video file (sampled at sample_fps)
    or a folder of images."""
    if os.path.isdir(source):
        paths = sorted(glob.glob(os.path.join(source, "*.jpg")) + glob.glob(os.path.join(source, "*.png")))
        for p in (paths * (n // max(1, len(paths)) + 1))[:n]:
            t0 = time.perf_counter()
            f = cv2.imread(p)
            yield f, (time.perf_counter() - t0) * 1000
    else:
        cap = cv2.VideoCapture(source)
        step = max(1, round((cap.get(cv2.CAP_PROP_FPS) or 25) / sample_fps))   # 5 fps by default, as in the pipeline
        i = got = 0
        while got < n:
            t0 = time.perf_counter()
            ok, f = cap.read()
            if not ok:
                break
            if i % step == 0:
                got += 1
                yield f, (time.perf_counter() - t0) * 1000 * step   # cost of decoding all frames in the step
            i += 1


def export_ncnn(weights, imgsz):
    """Export a .pt to NCNN at one image size; returns the model folder <weights>_<imgsz>_ncnn_model."""
    path = YOLO(weights).export(format="ncnn", imgsz=imgsz, verbose=False)
    dst = f"{weights[:-3]}_{imgsz}_ncnn_model"   # Ultralytics needs the "_ncnn_model" suffix
    if os.path.abspath(path) != os.path.abspath(dst):
        os.system(f'rm -rf "{dst}" && mv "{path}" "{dst}"')
    return dst


GUARD = {"max_c": 75.0, "resume_c": 65.0, "paused_s": 0.0, "pauses": 0, "peak_c": 0.0}


def cool_down():
    """Pause (outside the timed part) while the CPU is at or above GUARD['max_c'], until it reaches resume_c.
    Keeps a fanless Pi well below its 80 C throttling point, so timings are not distorted by throttling."""
    t = cpu_temp_c()
    if t is None:
        return
    GUARD["peak_c"] = max(GUARD["peak_c"], t)
    if t < GUARD["max_c"]:
        return
    print(f"  [guard] CPU {t} °C → pausing until {GUARD['resume_c']} °C", flush=True)
    t0 = time.time()
    while (cpu_temp_c() or 0) > GUARD["resume_c"]:
        time.sleep(5)
    GUARD["paused_s"] += time.time() - t0
    GUARD["pauses"] += 1
    print(f"  [guard] resumed after {time.time() - t0:.0f} s", flush=True)


def bench(model, source, imgsz, n, track, warmup=5):
    det_ms, dec_ms, boxes = [], [], []
    temp0 = cpu_temp_c()
    for k, (f, d) in enumerate(frames(source, n + warmup)):
        cool_down()
        t0 = time.perf_counter()
        if track:
            r = model.track(f, persist=True, tracker="bytetrack.yaml", imgsz=imgsz, conf=0.35,
                            max_det=1500, device="cpu", verbose=False)[0]
        else:
            r = model.predict(f, imgsz=imgsz, conf=0.35, max_det=1500, device="cpu", verbose=False)[0]
        ms = (time.perf_counter() - t0) * 1000
        if k >= warmup:
            det_ms.append(ms); dec_ms.append(d); boxes.append(len(r.boxes))
    if not det_ms:
        raise SystemExit(f"no frames read from {source}")
    det = statistics.median(det_ms)
    dec = statistics.median(dec_ms)
    return {
        "imgsz": imgsz,
        "frames": len(det_ms),
        "birds_per_frame_median": statistics.median(boxes),
        "model_ms_median": round(det, 1),
        "model_ms_p90": round(sorted(det_ms)[int(0.9 * (len(det_ms) - 1))], 1),
        "decode_ms_median": round(dec, 1),
        "fps_model_only": round(1000 / det, 2),
        "fps_with_decode": round(1000 / (det + dec), 2),
        "cpu_temp_start_c": temp0,
        "cpu_temp_end_c": cpu_temp_c(),
        "peak_rss_mb": peak_rss_mb(),
        "mem_available_mb_after": mem_mb()[1],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("weights"), ap.add_argument("source"), ap.add_argument("out_dir")
    ap.add_argument("--imgsz", type=int, nargs="+", default=[640])
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--ncnn", action="store_true")
    ap.add_argument("--track", action="store_true")
    ap.add_argument("--pt", action="store_true")
    ap.add_argument("--max-temp", type=float, default=75.0, help="pause at this CPU temperature (°C)")
    ap.add_argument("--resume-temp", type=float, default=65.0, help="resume below this CPU temperature (°C)")
    a = ap.parse_args()
    GUARD["max_c"], GUARD["resume_c"] = a.max_temp, a.resume_temp
    os.makedirs(a.out_dir, exist_ok=True)

    total, avail = mem_mb()
    report = {
        "board": read_text("/proc/device-tree/model").rstrip("\x00") or platform.node(),
        "os": platform.platform(), "python": platform.python_version(),
        "ram_total_mb": total, "ram_available_mb_start": avail,
        "weights": a.weights, "source": a.source, "mode": "detect+ByteTrack" if a.track else "detect",
        "runs": [],
    }
    print(f"{report['board']} · RAM {total} MB ({avail} MB free) · {report['mode']}\n")

    jobs = []
    if a.pt:
        jobs.append(("pytorch", a.weights, a.imgsz[0]))
    for s in a.imgsz:
        if a.ncnn and a.weights.endswith(".pt"):
            jobs.append(("ncnn", export_ncnn(a.weights, s), s))
        else:
            jobs.append(("pytorch" if a.weights.endswith(".pt") else "ncnn", a.weights, s))

    for fmt, w, s in jobs:
        res = bench(YOLO(w, task="detect"), a.source, s, a.n, a.track)
        res["format"] = fmt
        report["runs"].append(res)
        print(f"{fmt:<8} {s:>4}px  model {res['model_ms_median']:>7.1f} ms (p90 {res['model_ms_p90']:.0f})"
              f"  decode {res['decode_ms_median']:>5.1f} ms  → {res['fps_with_decode']:>5.2f} fps"
              f"  birds {res['birds_per_frame_median']:>4}  RSS {res['peak_rss_mb']} MB"
              f"  {res['cpu_temp_start_c']}→{res['cpu_temp_end_c']} °C")

    report["throttled"] = throttled()
    report["temperature_guard"] = {k: round(v, 1) for k, v in GUARD.items()}
    print(f"\nthrottling flags: {report['throttled']}  (0x0 = never throttled or under-volted)")
    print(f"temperature guard: peak {GUARD['peak_c']} °C, {GUARD['pauses']} pauses, "
          f"{GUARD['paused_s']:.0f} s paused (pauses are not counted in the timings)")
    json.dump(report, open(os.path.join(a.out_dir, "benchmark.json"), "w"), indent=2)
    print("saved:", os.path.join(a.out_dir, "benchmark.json"))


if __name__ == "__main__":
    main()
