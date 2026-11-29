"""Serve a video file as a live MJPEG network camera, like a cheap IP camera (for tests without a camera).

Frames are sent at the video's own frame rate and the file loops, so a client that falls behind loses
frames exactly as with a real camera. Faults can be injected, to test a client's recovery:
    GET /control?drop=30     the camera "reboots": open streams are closed and new ones refused for 30 s
    GET /control?freeze=30   the camera hangs: connections stay open but no frame is sent for 30 s Any OpenCV client reads it: cv2.VideoCapture("http://HOST:PORT/stream.mjpg").

    python cv-feasibility/scripts/virtual_camera.py VIDEO --port 8090 [--width 1280] [--quality 80] [--fps 12.5]
"""
from __future__ import annotations

import argparse
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import cv2

latest = {"jpg": None, "n": 0}
fault = {"down_until": 0.0, "freeze_until": 0.0}
cond = threading.Condition()


def producer(path: str, width: int | None, quality: int, loop: bool, out_fps: float | None):
    while True:
        cap = cv2.VideoCapture(path)
        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        step = max(1, round(fps / out_fps)) if out_fps else 1      # e.g. 25 -> 12.5 fps sends every 2nd frame
        t0, i = time.perf_counter(), 0
        while True:
            ok, f = cap.read()
            if not ok:
                break
            i += 1
            if (i - 1) % step:
                continue
            if width and f.shape[1] != width:
                f = cv2.resize(f, (width, int(f.shape[0] * width / f.shape[1])), interpolation=cv2.INTER_AREA)
            jpg = cv2.imencode(".jpg", f, [cv2.IMWRITE_JPEG_QUALITY, quality])[1].tobytes()
            with cond:
                latest["jpg"], latest["n"] = jpg, latest["n"] + 1
                cond.notify_all()
            wait = t0 + i / fps - time.perf_counter()
            if wait > 0:
                time.sleep(wait)
        cap.release()
        if not loop:
            break


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/control"):
            from urllib.parse import parse_qs, urlparse
            q = parse_qs(urlparse(self.path).query)
            for k in ("drop", "freeze"):
                if k in q:
                    fault[("down" if k == "drop" else "freeze") + "_until"] = time.time() + float(q[k][0])
                    print(f"{time.strftime('%H:%M:%S')} fault {k} {q[k][0]} s", flush=True)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok\n")
            return
        if time.time() < fault["down_until"]:
            self.close_connection = True                  # camera down: refuse
            return
        if not self.path.startswith("/stream"):
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
        self.end_headers()
        seen = 0
        try:
            while True:
                if time.time() < fault["down_until"]:
                    break                                 # camera reboots: drop the connection
                if time.time() < fault["freeze_until"]:
                    time.sleep(0.05)                      # camera hangs: connection open, nothing sent
                    continue
                with cond:
                    cond.wait_for(lambda: latest["n"] != seen, timeout=5)
                    jpg, seen = latest["jpg"], latest["n"]
                self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                                 + str(len(jpg)).encode() + b"\r\n\r\n" + jpg + b"\r\n")
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def log_message(self, *args):
        pass


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--port", type=int, default=8090)
    ap.add_argument("--width", type=int, default=None, help="resize frames (a 1080p MJPEG feed is heavy)")
    ap.add_argument("--quality", type=int, default=80)
    ap.add_argument("--fps", type=float, default=None, help="send fewer frames per second, like a camera substream")
    ap.add_argument("--no-loop", action="store_true")
    a = ap.parse_args()
    threading.Thread(target=producer, args=(a.video, a.width, a.quality, not a.no_loop, a.fps), daemon=True).start()
    print(f"streaming {a.video} at http://0.0.0.0:{a.port}/stream.mjpg", flush=True)
    ThreadingHTTPServer(("0.0.0.0", a.port), Handler).serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
