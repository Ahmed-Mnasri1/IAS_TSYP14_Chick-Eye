import sys, time, threading, json, os
from pathlib import Path
sys.path.insert(0, str(Path("scripts").resolve()))
import cv2
from behavioral_digital_twin import BehavioralDigitalTwin
from incident_ring_buffer import IncidentRingBuffer
from vision_publisher import vision_message
ring = IncidentRingBuffer(buffer_seconds=5, max_fps=5)
twin = BehavioralDigitalTwin()
buflock = threading.Lock()
last_push = -1.0
last_frames = 0
drops = []
exports = []
messages = []
rss_rows = []
def rss():
    return int(next(s for s in Path("/proc/self/status").read_text().splitlines() if s.startswith("VmRSS:")).split()[1])
def buffer_frame(frame, stamp, frame_number):
    global last_push, last_frames
    last_frames = frame_number
    if frame_number % 5 == 1:
        scaled = cv2.resize(frame,(480, 2*round(frame.shape[0]*480/frame.shape[1]/2)),interpolation=cv2.INTER_AREA)
        with buflock:
            ring.push(scaled, timestamp=stamp)
def process(result, xyxy, frame, wall_elapsed, next_due, start):
    h, w = frame.shape[:2]
    boxes = result.boxes
    ids = boxes.id.int().tolist() if boxes is not None and boxes.id is not None else []
    dets = [dict(box=[float(x),float(y),float(a-x),float(b-y)], track_id=ids[i] if i<len(ids) else None, confidence=float(boxes.conf[i])) for i,(x,y,a,b) in enumerate(xyxy)]
    t = time.perf_counter()
    alerts = twin.update(detections=dets, frame_wh=(w,h), zone_activity=None, now=wall_elapsed)
    twin_ms = (time.perf_counter()-t)*1000
    published = []
    forced = not any(e["forced"] for e in exports) and wall_elapsed >= 60
    trials = [(a,False) for a in alerts]
    if forced:
        trials.append((dict(track_id=42,bird_box=[w*.25,h*.25,w*.15,h*.15],type="isolated_bird",confidence=.88,_score=.88),True))
    for a,is_forced in trials:
        with buflock:
            snapshot = IncidentRingBuffer(buffer_seconds=5,max_fps=5)
            snapshot.frames.extend(ring.frames)
        path = Path(sys.argv[3]) / "clips"
        x,y,bw,bh = a["bird_box"]
        scale = snapshot.frames[-1][1].shape[1]/w
        before = last_frames
        t = time.perf_counter()
        clip = snapshot.export_incident(track_id=a["track_id"],bird_box=[p*scale for p in (x,y,bw,bh)], alert_type=a["type"], score=a.get("_score",.88), out_dir=path)
        elapsed = time.perf_counter()-t
        arrived = last_frames-before
        media = clip["clip_path"]
        cap = cv2.VideoCapture(media) if media else None
        n = cap.get(cv2.CAP_PROP_FRAME_COUNT) if cap else 0
        fps = cap.get(cv2.CAP_PROP_FPS) if cap else 0
        playable = cap.read()[0] if cap else False
        if cap: cap.release()
        event = dict(forced=is_forced, wall_s=wall_elapsed, seconds=elapsed, frames_arrived_during_export=arrived, playable=playable, bytes=Path(media).stat().st_size if media else 0, clip_seconds=n/fps if fps else None, path=media)
        exports.append(event)
        print("EXPORT",json.dumps(event),flush=True)
        published.append({**{k:a[k] for k in ("track_id","bird_box","type","confidence")}, "clip_url":clip["clip_url"],"snapshot_url":clip["snapshot_url"]})
    msg=vision_message(zone=1,model=Path(sys.argv[1]).name,frame_width=w,frame_height=h,detections=dets,quality={"ok":True,"reason":None},activity=None,health_alerts=published)
    messages.append(msg)
    with buflock:
        buffer_bytes=sum(f.nbytes for _,f in ring.frames)
    rss_rows.append((wall_elapsed,rss(),buffer_bytes))
    return twin_ms,len(ids),time.monotonic()-start,next_due-start
src = Path("scripts/pi_live_latest_replay.py").read_text()
patches = [
("            with lock:\n                latest.update(","            buffer_frame(frame, video_time, total_frames_read + 1)\n            with lock:\n                latest.update("),
("            rows.append(row)","            row.update(zip(('twin_ms','tracks','finished_s','slot_due_s'), process(result, xyxy, frame, wall_elapsed, next_due, start)))\n            rows.append(row)"),
('        "cpu_temp_c",','        "cpu_temp_c", "twin_ms", "tracks", "finished_s", "slot_due_s",'),
('    print(json.dumps(summary, indent=2))','    print(json.dumps(summary, indent=2))\n    (out_dir / "extra.json").write_text(json.dumps(dict(exports=exports,rss=rss_rows,messages=messages)))'),
]
for old,new in patches:
    assert src.count(old)==1,old
    src=src.replace(old,new)
exec(compile(src,"scripts/pi_live_latest_replay.py","exec"))
