"""Local HTTP API of the edge box (FastAPI). Read side: state, history, events, KPIs from SQLite.
Write side: manual commands and farmer feedback, published on the bus as the `bridge` user
(the only one the broker ACL lets send them). The Firebase bridge (Step 7) and local tools use it.

Every route except /health needs `Authorization: Bearer <token>`. Users and roles come with
Firebase Auth in Step 7; here the token stands for "an authorised farm operator".

/camera/* (what the vision sees, for the app's Camera tab on the farm network) also accepts a
separate, read-only camera token, and accepts it as `?token=` because an <img> or a video player
cannot set a header. The camera token opens no other route. Images are never public.
"""
from __future__ import annotations

import secrets
import time
from pathlib import Path
from typing import Callable, Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, Response, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, model_validator

from spg.agent.scheduler import ModeScheduler
from spg.climate import StressIndex
from spg.config import Config
from spg.kpi import compute_kpis, compute_kpis_by_mode
from spg.runtime.bus import Bus
from spg.runtime.topics import Topics
from spg.schemas import errors as schema_errors
from spg.timeutil import iso, parse_iso

from .camera import BOUNDARY, CameraHub
from .db import Store


class ManualIn(BaseModel):
    mode: Literal["MANUAL", "AUTO"]
    fan_pct: float | None = Field(default=None, ge=0, le=100)
    user: str = Field(min_length=1, max_length=64)
    reason: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def _fan_for_manual(self):
        if self.mode == "MANUAL" and self.fan_pct is None:
            raise ValueError("fan_pct is required in MANUAL mode")
        return self


class FeedbackIn(BaseModel):
    action: Literal["ack", "confirm", "reject"]
    user: str = Field(min_length=1, max_length=64)
    comment: str | None = Field(default=None, max_length=500)


def _ts(s: str | None, default: float) -> float:
    if s is None:
        return default
    v = parse_iso(s)
    if v is None:
        raise HTTPException(422, f"bad timestamp {s!r} (ISO 8601 expected)")
    return v


def create_app(store: Store, bus: Bus, cfg: Config, token: str,
               clock: Callable[[], float] = time.time, ingest_errors: list | None = None,
               schedule: ModeScheduler | None = None, camera: CameraHub | None = None,
               camera_token: str | None = None, cors_origins: list[str] | None = None) -> FastAPI:
    if not token or len(token) < 16:
        raise ValueError("API token must be at least 16 characters")
    if camera_token is not None and (len(camera_token) < 16 or camera_token == token):
        raise ValueError("camera token must be at least 16 characters and differ from the API token")
    t = Topics(cfg.farm["farm_id"])
    zones = {z["id"] for z in cfg.farm["zones"]}
    stress = StressIndex(cfg.agent["stress_index"], cfg.age_curve.reference_rh_pct)
    tel_period = cfg.timing["telemetry_period_s"]
    schedule = schedule or ModeScheduler.from_config(cfg.agent.get("comparison"))
    bearer = HTTPBearer(auto_error=False)

    def auth(cred: HTTPAuthorizationCredentials | None = Depends(bearer)) -> None:
        if cred is None or not secrets.compare_digest(cred.credentials, token):
            raise HTTPException(401, "missing or invalid token", headers={"WWW-Authenticate": "Bearer"})

    def zone_ok(zone: int) -> int:
        if zone not in zones:
            raise HTTPException(404, f"unknown zone {zone}")
        return zone

    def camera_auth(request: Request, cred: HTTPAuthorizationCredentials | None = Depends(bearer)) -> None:
        given = cred.credentials if cred is not None else request.query_params.get("token", "")
        ok = [t for t in (token, camera_token) if t]
        if not given or not any(secrets.compare_digest(given, t) for t in ok):
            raise HTTPException(401, "missing or invalid token", headers={"WWW-Authenticate": "Bearer"})

    def hub(zone: int) -> CameraHub:
        zone_ok(zone)
        if camera is None or camera.zone != zone:
            raise HTTPException(404, "no camera for this zone")
        return camera

    app = FastAPI(title="SPG edge API", version="0.2.0")
    if cors_origins:       # the web build of the app on the farm network (development)
        app.add_middleware(CORSMiddleware, allow_origins=cors_origins, allow_methods=["GET"],
                           allow_headers=["Authorization"],
                           expose_headers=["X-SPG-Ts", "X-SPG-Frame", "X-SPG-Detections", "X-SPG-Boxes-From"])
    secured = [Depends(auth)]
    cam_secured = [Depends(camera_auth)]

    jury_page = (Path(__file__).with_name("jury.html")).read_text(encoding="utf-8")

    @app.get("/jury", response_class=HTMLResponse)
    def jury():
        """The big screen for a room (camera with boxes, fan, felt temperature, alerts, who is in charge).
        The page holds no data: it asks the secured routes with the token given in its URL fragment."""
        return HTMLResponse(jury_page, headers={"Cache-Control": "no-store"})

    @app.get("/health")
    def health():
        return {"ok": True, "ts": iso(clock()), "rows": store.counts(),
                "ingest_errors": len(ingest_errors) if ingest_errors is not None else None}

    @app.get("/zones/{zone}/state", dependencies=secured)
    def state(zone: int):
        zone_ok(zone)
        tel = store.latest_telemetry(zone)
        age = None if tel is None else round(clock() - parse_iso(tel["ts"]), 1)
        return {"zone": zone, "telemetry": tel, "decision": store.latest_decision(zone),
                "active_events": store.events(zone=zone, active_only=True),
                "telemetry_age_s": age, "online": age is not None and age <= 3 * tel_period}

    @app.get("/zones/{zone}/history", dependencies=secured)
    def history(zone: int, from_: str | None = Query(None, alias="from"), to: str | None = None,
                bucket_s: int = Query(300, ge=0, le=86400)):
        zone_ok(zone)
        now = clock()
        t_to, t_from = _ts(to, now), _ts(from_, now - 86400)
        if t_from > t_to:
            raise HTTPException(422, "'from' is after 'to'")
        if bucket_s == 0:
            return {"bucket_s": 0, "points": store.telemetry(zone, t_from, t_to)}
        points = [{**r, "ts": iso(r.pop("b"))} for r in store.history(zone, t_from, t_to, bucket_s)]
        return {"bucket_s": bucket_s, "points": points}

    @app.get("/events", dependencies=secured)
    def events(zone: int | None = None, active: bool = False, from_: str | None = Query(None, alias="from"),
               to: str | None = None, limit: int = Query(200, ge=1, le=1000)):
        return store.events(zone=zone, active_only=active, t_from=_ts(from_, float("-inf")),
                            t_to=_ts(to, float("inf")), limit=limit)

    @app.get("/events/{event_id}", dependencies=secured)
    def event(event_id: str):
        ev = store.event(event_id)
        if ev is None:
            raise HTTPException(404, "unknown event")
        return ev

    @app.post("/events/{event_id}/feedback", status_code=202, dependencies=secured)
    def feedback(event_id: str, body: FeedbackIn):
        if store.event(event_id) is None:
            raise HTTPException(404, "unknown event")
        msg = {"ts": iso(clock()), "event_id": event_id, "action": body.action, "user": body.user,
               "comment": body.comment}
        bus.publish(t.feedback(event_id), msg, qos=1)
        return {"sent": msg}

    @app.post("/zones/{zone}/manual", status_code=202, dependencies=secured)
    def manual(zone: int, body: ManualIn):
        zone_ok(zone)
        cmd = {"ts": iso(clock()), "zone": zone, "mode": body.mode, "user": body.user}
        if body.mode == "MANUAL":
            cmd["fan_pct"] = body.fan_pct
        if body.reason:
            cmd["reason"] = body.reason
        problems = schema_errors("manual_command", cmd)
        if problems:
            raise HTTPException(422, problems)
        bus.publish(t.cmd_manual(zone), cmd, qos=1)
        # Applied when the controller's telemetry shows it (mode, fan_request_pct): see /state.
        return {"sent": cmd}

    @app.get("/zones/{zone}/kpis", dependencies=secured)
    def kpis(zone: int, from_: str | None = Query(None, alias="from"), to: str | None = None,
             by_mode: bool = False):
        """Pilot KPIs. Temperatures come from the reference probe (t_ref_c) when present.
        by_mode=true: A vs C trial KPIs (transitions excluded, one line per half-day)."""
        zone_ok(zone)
        t_from, t_to = _ts(from_, float("-inf")), _ts(to, float("inf"))
        tel = store.telemetry(zone, t_from, t_to)
        evs = store.events(zone=zone, t_from=t_from, t_to=t_to, limit=100000)
        decs = store.decisions(zone, t_from, t_to)
        if by_mode:
            k = compute_kpis_by_mode(tel, evs, [], stress, tel_period, cfg.age_curve, schedule, decs)
            for m in k.get("by_mode", {}).values():
                m["alerting"]["sms_sent"] = None
            return k
        k = compute_kpis(tel, evs, [], stress, tel_period, cfg.age_curve, decisions=decs)
        k["alerting"]["sms_sent"] = None     # SMS leave from the ESP32's modem, not over the bus
        return k

    # ------------------------------------------------------------------ camera (Camera tab, local)
    @app.get("/zones/{zone}/camera/status", dependencies=cam_secured)
    def camera_status(zone: int):
        return hub(zone).status()

    @app.get("/zones/{zone}/camera/frame.jpg", dependencies=cam_secured)
    def camera_frame(zone: int, overlay: bool = False):
        out = hub(zone).frame_bytes(overlay)
        if out is None:
            raise HTTPException(503, "camera offline: no frame yet")
        jpeg, headers = out
        return Response(jpeg, media_type="image/jpeg", headers={**headers, "Cache-Control": "no-store"})

    @app.get("/zones/{zone}/camera/media/{event_id}", dependencies=cam_secured)
    def camera_media(zone: int, event_id: str):
        m = hub(zone).media.get(event_id)
        if m is None:
            raise HTTPException(404, "no media for this event")
        return m

    @app.get("/zones/{zone}/camera/stream.mjpg", dependencies=cam_secured)
    def camera_stream(zone: int, overlay: bool = False, frames: int | None = Query(None, ge=1, le=100000)):
        h = hub(zone)
        if h.frame is None:
            raise HTTPException(503, "camera offline: no frame yet")
        return StreamingResponse(h.mjpeg(overlay, frames), media_type=f"multipart/x-mixed-replace; boundary={BOUNDARY}",
                                 headers={"Cache-Control": "no-store"})

    return app
