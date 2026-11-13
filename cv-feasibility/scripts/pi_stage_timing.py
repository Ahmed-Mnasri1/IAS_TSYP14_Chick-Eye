"""Split the per-frame time on the Pi into stages, to see what an AI accelerator (Hailo) would speed up.

pi_benchmark.py timed "detect + ByteTrack" as one number (816 ms at 640 px). An accelerator only
runs the neural network, so this script times each stage on its own, frame by frame:

  decode       read the frame from the video                         CPU (a CSI camera avoids most of it)
  preprocess   resize / letterbox / normalise the image              CPU
  inference    the YOLO network itself                               → this is what Hailo replaces
  postprocess  NMS: turn raw outputs into boxes                       CPU (Hailo's YOLO models can do NMS on the chip)
  overhead     Ultralytics glue around the three steps above         CPU
  tracking     ByteTrack matching boxes to existing tracks            CPU, always

From these it computes the fps ceiling if inference (and optionally NMS) took zero time: the best any
accelerator could do while tracking stays on the Pi 4 CPU. A Pi 5 CPU is roughly 2-3x faster.

Usage (on the Pi, from ~/chickeye or cv-feasibility/):
  python scripts/pi_stage_timing.py model/yolo11n_multisource.pt 0002.ps results/pi4_stage_timing \
         --imgsz 640 --n 60

  weights      a .pt (uses the <weights>_<imgsz>_ncnn_model folder pi_benchmark.py left, or exports it)
               or an existing *_ncnn_model folder
  --sample-fps frames per second taken from the video (default 5, as in the pipeline and pi_benchmark.py)
  --max-temp 75 --resume-temp 65   same fanless temperature guard as pi_benchmark.py

Output: <out_dir>/stage_timing.json and a table on screen.
"""

import argparse, json, os, platform, statistics, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pi_benchmark import GUARD, cool_down, cpu_temp_c, export_ncnn, frames, mem_mb, peak_rss_mb, read_text, throttled
from ultralytics import YOLO
from ultralytics.trackers.byte_tracker import BYTETracker
from ultralytics.utils import IterableSimpleNamespace
from ultralytics.utils.checks import check_yaml

try:                                    # recent Ultralytics
    from ultralytics.utils import YAML
    load_yaml = YAML.load
except ImportError:                     # 8.3.x and older
    from ultralytics.utils import yaml_load as load_yaml

STAGES = ["decode", "preprocess", "inference", "postprocess", "overhead", "tracking"]


def new_tracker():
    """The same ByteTrack that model.track(tracker="bytetrack.yaml") builds, but called by hand so it can be timed."""
    cfg = IterableSimpleNamespace(**load_yaml(check_yaml("bytetrack.yaml")))
    cfg.device = "cpu"
    try:
        return BYTETracker(args=cfg, frame_rate=30)      # 8.3.x
    except TypeError:
        return BYTETracker(args=cfg)                     # 8.4+: no frame_rate argument


def p90(xs):
    return sorted(xs)[int(0.9 * (len(xs) - 1))]


def run(model, source, imgsz, n, sample_fps, warmup=5):
    tracker = new_tracker()
    ms = {k: [] for k in STAGES}
    boxes, tracks = [], []
    temp0 = cpu_temp_c()
    for k, (f, dec) in enumerate(frames(source, n + warmup, sample_fps)):
        cool_down()                                      # outside the timed part

        t0 = time.perf_counter()
        r = model.predict(f, imgsz=imgsz, conf=0.35, max_det=1500, device="cpu", verbose=False)[0]
        wall = (time.perf_counter() - t0) * 1000

        t0 = time.perf_counter()
        det = r.boxes.cpu().numpy()
        out = tracker.update(det, f)                     # rows = active tracks
        trk = (time.perf_counter() - t0) * 1000

        if k < warmup:
            continue
        sp = r.speed                                     # Ultralytics' own per-step timings, ms
        ms["decode"].append(dec)
        ms["preprocess"].append(sp["preprocess"])
        ms["inference"].append(sp["inference"])
        ms["postprocess"].append(sp["postprocess"])
        ms["overhead"].append(max(0.0, wall - sp["preprocess"] - sp["inference"] - sp["postprocess"]))
        ms["tracking"].append(trk)
        boxes.append(len(det))
        tracks.append(len(out))
    if not boxes:
        raise SystemExit(f"no frames read from {source}")

    med = {k: round(statistics.median(v), 1) for k, v in ms.items()}
    total = sum(med.values())
    keep_nms = total - med["inference"]                          # accelerator runs the network only
    keep_none = keep_nms - med["postprocess"]                    # accelerator also does NMS
    return {
        "imgsz": imgsz,
        "frames": len(boxes),
        "sample_fps": sample_fps,
        "birds_per_frame_median": statistics.median(boxes),
        "tracks_per_frame_median": statistics.median(tracks),
        "ms_median": med,
        "ms_p90": {k: round(p90(v), 1) for k, v in ms.items()},
        "share_pct": {k: round(100 * v / total, 1) for k, v in med.items()},
        "total_ms": round(total, 1),
        "fps_now": round(1000 / total, 2),
        "fps_ceiling_inference_offloaded": round(1000 / keep_nms, 2),
        "fps_ceiling_inference_and_nms_offloaded": round(1000 / keep_none, 2),
        "fps_ceiling_inference_and_nms_offloaded_no_decode": round(1000 / (keep_none - med["decode"]), 2),
        "tracking_only_fps": round(1000 / med["tracking"], 2),
        "cpu_temp_start_c": temp0,
        "cpu_temp_end_c": cpu_temp_c(),
        "peak_rss_mb": peak_rss_mb(),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("weights"), ap.add_argument("source"), ap.add_argument("out_dir")
    ap.add_argument("--imgsz", type=int, nargs="+", default=[640])
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--sample-fps", type=float, default=5)
    ap.add_argument("--max-temp", type=float, default=75.0)
    ap.add_argument("--resume-temp", type=float, default=65.0)
    a = ap.parse_args()
    GUARD["max_c"], GUARD["resume_c"] = a.max_temp, a.resume_temp
    os.makedirs(a.out_dir, exist_ok=True)

    total_mb, avail_mb = mem_mb()
    report = {
        "board": read_text("/proc/device-tree/model").rstrip("\x00") or platform.node(),
        "os": platform.platform(), "python": platform.python_version(),
        "ram_total_mb": total_mb, "ram_available_mb_start": avail_mb,
        "weights": a.weights, "source": a.source, "format": "ncnn", "runs": [],
    }
    print(f"{report['board']} · RAM {total_mb} MB · stage timing, detect then ByteTrack\n")

    for s in a.imgsz:
        w = a.weights
        if w.endswith(".pt"):
            done = f"{w[:-3]}_{s}_ncnn_model"            # left by pi_benchmark.py: reuse it
            w = done if os.path.isdir(done) else export_ncnn(w, s)
        res = run(YOLO(w, task="detect"), a.source, s, a.n, a.sample_fps)
        report["runs"].append(res)

        m, sh = res["ms_median"], res["share_pct"]
        print(f"── {s} px · {res['frames']} frames · {res['birds_per_frame_median']:.0f} birds, "
              f"{res['tracks_per_frame_median']:.0f} tracks per frame")
        for k in STAGES:
            tag = "  ← accelerator" if k == "inference" else ""
            print(f"   {k:<12} {m[k]:>7.1f} ms  (p90 {res['ms_p90'][k]:>6.1f})  {sh[k]:>5.1f} %{tag}")
        print(f"   {'total':<12} {res['total_ms']:>7.1f} ms  → {res['fps_now']:.2f} fps now")
        print(f"   ceiling if inference took 0 ms:            {res['fps_ceiling_inference_offloaded']:>6.2f} fps")
        print(f"   ceiling if inference + NMS took 0 ms:      {res['fps_ceiling_inference_and_nms_offloaded']:>6.2f} fps")
        print(f"   ... and no video decode (CSI camera):      "
              f"{res['fps_ceiling_inference_and_nms_offloaded_no_decode']:>6.2f} fps")
        print(f"   ByteTrack alone:                           {res['tracking_only_fps']:>6.2f} fps\n")

    report["throttled"] = throttled()
    report["temperature_guard"] = {k: round(v, 1) for k, v in GUARD.items()}
    print(f"throttling flags: {report['throttled']}  ·  temperature guard: peak {GUARD['peak_c']} °C, "
          f"{GUARD['pauses']} pauses, {GUARD['paused_s']:.0f} s paused (not counted)")
    out = os.path.join(a.out_dir, "stage_timing.json")
    json.dump(report, open(out, "w"), indent=2)
    print("saved:", out)


if __name__ == "__main__":
    main()
