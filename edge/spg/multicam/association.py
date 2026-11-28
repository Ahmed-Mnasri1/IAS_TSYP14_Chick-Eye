"""Cross-camera identity: one global id per bird, whichever cameras see it.

Each camera keeps its own tracker (ByteTrack in vision_publisher.py), so it sends local track ids
that mean nothing to the other cameras. Here every detection is put on the shared floor map and:

1. a (camera, local id) pair already linked to a global track stays on it (identity persists);
2. a new local id is matched to the nearest global track that this camera does not already see:
   the same bird seen by a second camera in an overlap, a bird walking from A's view into B's,
   or a bird coming back out of a blind spot (the gate grows with the time it was out of sight);
3. what is left becomes a new global track;
4. two global tracks that stay together in an overlap, each seen by different cameras, for a few
   frames in a row are merged: they were one bird that each camera picked up on its own.

A track that stops being seen inside a camera's view is a missed detection and is dropped quickly.
A track that disappears into an area no camera sees is kept as *hidden* at its last position: the
bird is most likely still there, and the crowding analysis needs it.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .geometry import Point, dist
from .layout import ZoneLayout

INF = float("inf")


def assign(cost: list[list[float]]) -> list[tuple[int, int]]:
    """Minimum-cost assignment (Hungarian, Kuhn-Munkres). Returns (row, col) pairs; cost may be INF."""
    n = len(cost)
    m = len(cost[0]) if n else 0
    if not n or not m:
        return []
    if n > m:
        return [(r, c) for c, r in assign([list(col) for col in zip(*cost)])]
    big = 1e9
    a = [[big if v == INF else v for v in row] for row in cost]
    u, v = [0.0] * (n + 1), [0.0] * (m + 1)
    p, way = [0] * (m + 1), [0] * (m + 1)
    for i in range(1, n + 1):
        p[0], j0 = i, 0
        minv, used = [INF] * (m + 1), [False] * (m + 1)
        while True:
            used[j0] = True
            i0, delta, j1 = p[j0], INF, 0
            for j in range(1, m + 1):
                if not used[j]:
                    cur = a[i0 - 1][j - 1] - u[i0] - v[j]
                    if cur < minv[j]:
                        minv[j], way[j] = cur, j0
                    if minv[j] < delta:
                        delta, j1 = minv[j], j
            for j in range(m + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break
    return [(p[j] - 1, j - 1) for j in range(1, m + 1) if p[j] and a[p[j] - 1][j - 1] < big]


@dataclass
class Obs:
    cam: str
    tid: int | None
    xy: Point
    t: float
    conf: float | None = None
    box: list | None = None
    sigma: float = 0.05


@dataclass
class Track:
    gid: int
    xy: Point
    t: float                       # last time any camera saw it
    born: float
    links: dict[str, int] = field(default_factory=dict)     # camera -> its local track id
    obs: list[Obs] = field(default_factory=list)            # this frame's observations
    hits: int = 0
    state: str = "seen"            # seen | missed (should be visible, is not) | hidden (in a blind area)

    @property
    def cams(self) -> set[str]:
        return {o.cam for o in self.obs}


class GlobalTracker:
    def __init__(self, layout: ZoneLayout, c: dict):
        self.layout = layout
        self.match_gate = float(c.get("match_gate_m", 0.2))
        self.speed = float(c.get("bird_speed_m_s", 0.3))
        self.reid_max = float(c.get("reid_gate_max_m", 1.0))
        self.link_break = float(c.get("link_break_m", 0.5))
        self.merge_m = float(c.get("merge_m", 0.12))
        self.merge_frames = int(c.get("merge_frames", 3))
        self.missed_forget_s = float(c.get("missed_forget_s", 30))
        self.hidden_forget_s = float(c.get("hidden_forget_s", 1800))
        self.count_tolerance = int(c.get("count_tolerance", 1))
        self.tracks: dict[int, Track] = {}
        self._by_link: dict[tuple[str, int], int] = {}
        self._merge_votes: dict[tuple[int, int], int] = {}
        self._next = 1
        self.merges = 0

    # ------------------------------------------------------------------ one fusion frame
    def update(self, observations: list[Obs], now: float, online: set[str]) -> list[Track]:
        for tr in self.tracks.values():
            tr.obs = []
        pool = self._apply_links(observations)
        self._match_pool(pool, now)
        seen = [tr for tr in self.tracks.values() if tr.obs]
        for tr in seen:
            self._refresh(tr)
        self._merge_duplicates(seen)
        self._age(now, online)
        return [tr for tr in self.tracks.values() if tr.obs]

    def _apply_links(self, observations: list[Obs]) -> list[Obs]:
        pool: list[Obs] = []
        groups: dict[int, list[Obs]] = {}
        for o in observations:
            gid = self._by_link.get((o.cam, o.tid)) if o.tid is not None else None
            if gid is None or gid not in self.tracks:
                pool.append(o)
            else:
                groups.setdefault(gid, []).append(o)
        for gid, obs in groups.items():
            tr = self.tracks[gid]
            # Two cameras' local ids both point here but now disagree on where the bird is:
            # one of the local trackers switched identity. Keep the one closest to the track.
            obs.sort(key=lambda o: dist(o.xy, tr.xy))
            keep = [obs[0]]
            for o in obs[1:]:
                if o.cam in {k.cam for k in keep} or any(dist(o.xy, k.xy) > self.link_break for k in keep):
                    self._unlink(o.cam, o.tid)
                    pool.append(o)
                else:
                    keep.append(o)
            tr.obs = keep
        return pool

    def _gate(self, tr: Track, o: Obs) -> float:
        return min(self.reid_max, self.match_gate + self.speed * abs(o.t - tr.t))

    def _match_pool(self, pool: list[Obs], now: float) -> None:
        by_cam: dict[str, list[Obs]] = {}
        for o in pool:
            by_cam.setdefault(o.cam, []).append(o)
        for cam in sorted(by_cam):
            obs = by_cam[cam]
            present = {o.tid for o in obs} | {o.tid for tr in self.tracks.values() for o in tr.obs if o.cam == cam}
            cands = [tr for tr in self.tracks.values()
                     if cam not in tr.cams and not (cam in tr.links and tr.links[cam] in present)]
            cost = []
            for o in obs:
                row = []
                for tr in cands:
                    d, g = dist(o.xy, tr.xy), self._gate(tr, o)
                    # normalised: a lost track far away must not beat a fresh one close by
                    row.append(d / g if d <= g else INF)
                cost.append(row)
            matched = set()
            for r, c in assign(cost) if cands else []:
                cands[c].obs.append(obs[r])
                matched.add(r)
            for r, o in enumerate(obs):
                if r not in matched:
                    tr = Track(self._next, o.xy, o.t, now, obs=[o])
                    self.tracks[tr.gid] = tr
                    self._next += 1

    def _refresh(self, tr: Track) -> None:
        wsum = sum(1 / o.sigma ** 2 for o in tr.obs)
        x = sum(o.xy[0] / o.sigma ** 2 for o in tr.obs) / wsum
        y = sum(o.xy[1] / o.sigma ** 2 for o in tr.obs) / wsum
        tr.xy = self.layout.clamp((x, y))
        tr.t = max(o.t for o in tr.obs)
        tr.hits += 1
        tr.state = "seen"
        for o in tr.obs:
            if o.tid is None:
                continue
            old = tr.links.get(o.cam)
            if old is not None and old != o.tid:
                self._by_link.pop((o.cam, old), None)
            prev = self._by_link.get((o.cam, o.tid))
            if prev is not None and prev != tr.gid and prev in self.tracks:
                self.tracks[prev].links.pop(o.cam, None)
            tr.links[o.cam] = o.tid
            self._by_link[(o.cam, o.tid)] = tr.gid

    def _merge_duplicates(self, seen: list[Track]) -> None:
        votes: dict[tuple[int, int], int] = {}
        for i, a in enumerate(seen):
            for b in seen[i + 1:]:
                if a.gid not in self.tracks or b.gid not in self.tracks:
                    continue
                if a.cams & b.cams or dist(a.xy, b.xy) > self.merge_m:
                    continue
                # each camera set must actually see the other's position: in an overlap
                if not (all(self.layout.cameras[c].sees(b.xy) for c in a.cams)
                        and all(self.layout.cameras[c].sees(a.xy) for c in b.cams)):
                    continue
                key = (min(a.gid, b.gid), max(a.gid, b.gid))
                votes[key] = self._merge_votes.get(key, 0) + 1
        self._merge_votes = votes
        for (g1, g2), n in list(votes.items()):
            if n >= self.merge_frames and g1 in self.tracks and g2 in self.tracks:
                self._merge(g1, g2)
                votes.pop((g1, g2))

    def _merge(self, keep_gid: int, drop_gid: int) -> None:
        keep, drop = self.tracks[keep_gid], self.tracks.pop(drop_gid)
        if drop.born < keep.born:
            keep.born = drop.born
        keep.obs += drop.obs
        for cam, tid in drop.links.items():
            keep.links.setdefault(cam, tid)
            self._by_link[(cam, tid)] = keep_gid
        self._refresh(keep)
        self.merges += 1

    def _unlink(self, cam: str, tid: int | None) -> None:
        gid = self._by_link.pop((cam, tid), None)
        if gid in self.tracks and self.tracks[gid].links.get(cam) == tid:
            del self.tracks[gid].links[cam]

    def _age(self, now: float, online: set[str]) -> None:
        for gid, tr in list(self.tracks.items()):
            if tr.obs:
                continue
            visible = bool(self.layout.cameras_seeing(tr.xy, online))
            tr.state = "missed" if visible else "hidden"
            limit = self.missed_forget_s if visible else self.hidden_forget_s
            if now - tr.t > limit:
                self._drop(gid)
        # Never hold more birds than the flock: forget the hidden ones unseen the longest first.
        n = self.layout.expected_birds
        if n is not None:
            extra = len(self.tracks) - (n + self.count_tolerance)
            for tr in sorted((t for t in self.tracks.values() if not t.obs), key=lambda t: t.t)[:max(0, extra)]:
                self._drop(tr.gid)

    def _drop(self, gid: int) -> None:
        tr = self.tracks.pop(gid)
        for cam, tid in tr.links.items():
            if self._by_link.get((cam, tid)) == gid:
                del self._by_link[(cam, tid)]

    # ------------------------------------------------------------------ views
    def hidden(self) -> list[Track]:
        return [t for t in self.tracks.values() if not t.obs and t.state == "hidden"]
