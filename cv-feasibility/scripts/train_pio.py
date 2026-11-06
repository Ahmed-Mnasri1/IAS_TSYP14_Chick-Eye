"""Gentle fine-tune of YOLO11n on PIO with a GPU temperature guard.

Usage: python train_pio.py <data.yaml> <project_dir> <run_name> <epochs>
The guard pauses training whenever the GPU reaches 83 C and resumes below 72 C.
"""

import sys, time, subprocess
from ultralytics import YOLO

HOT, COOL = 83, 72
state = {"batches": 0, "max_temp": 0, "paused_s": 0.0}


def gpu_temp():
    out = subprocess.run(
        ["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"],
        capture_output=True,
        text=True,
    ).stdout.strip()
    return int(out.splitlines()[0]) if out else 0


def guard(trainer):
    state["batches"] += 1
    if state["batches"] % 15:
        return
    t = gpu_temp()
    state["max_temp"] = max(state["max_temp"], t)
    if t >= HOT:
        print(f"[guard] GPU {t} C -> pausing", flush=True)
        t0 = time.time()
        while gpu_temp() > COOL:
            time.sleep(5)
        state["paused_s"] += time.time() - t0
        print(f"[guard] resumed after {time.time() - t0:.0f}s", flush=True)


def epoch_log(trainer):
    m = trainer.metrics or {}
    print(
        f"[epoch {trainer.epoch + 1}] mAP50={m.get('metrics/mAP50(B)', 0):.3f} "
        f"mAP50-95={m.get('metrics/mAP50-95(B)', 0):.3f} maxGPU={state['max_temp']}C",
        flush=True,
    )


if __name__ == "__main__":
    data, project, name, epochs = (
        sys.argv[1],
        sys.argv[2],
        sys.argv[3],
        int(sys.argv[4]),
    )
    model = YOLO("yolo11n.pt")
    model.add_callback("on_train_batch_end", guard)
    model.add_callback("on_fit_epoch_end", epoch_log)
    t0 = time.time()
    model.train(
        data=data,
        epochs=epochs,
        imgsz=640,
        batch=4,
        workers=0,
        device=0,
        amp=True,
        max_det=1500,
        project=project,
        name=name,
        exist_ok=True,
        plots=False,
        patience=50,
        verbose=False,
    )
    print(
        f"[done] train time {time.time() - t0:.0f}s, paused {state['paused_s']:.0f}s, "
        f"max GPU {state['max_temp']} C",
        flush=True,
    )
