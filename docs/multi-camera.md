# Multi-camera fusion: several cameras, one logical map of the house

**Status: implemented, tested in simulation and on real 4-camera footage (2026-11-28). Off by default** (`config/cameras.yaml`,
`multicam.enabled: false`) until the cameras are mounted and calibrated with real floor markers.

## The problem

One camera cannot see a whole house. With several, each one sees part of the floor, two of them may
see the same strip (an overlap), and some floor is seen by none (a blind spot: between views, behind a
heater hood, the corners under an angled camera).

When the birds are cold they gather, often in a corner or under the heat source. If that huddle sits
where views meet, camera A sees "a few birds at the edge of its picture", camera B the same, camera C
sees an empty floor, and none of them calls it a gathering. The flock is huddling and nobody notices.

The opposite mistake also happens: a bird in the A | B overlap is counted twice, and a bird that walks
from A's view into B's becomes a "new" bird.

## The idea

Every camera keeps doing what it already does (detect, track locally, publish contract v1). A fusion
service on the Pi puts every detection onto **one floor map in metres**, shared by all cameras, and
reasons there:

```mermaid
flowchart LR
  A["Camera A<br/>YOLO + ByteTrack"] -- "zone/1/vision/cam/A" --> F
  B["Camera B"] -- "zone/1/vision/cam/B" --> F
  C["Camera C"] -- "zone/1/vision/cam/C" --> F
  subgraph PI["Raspberry Pi"]
    F["Fusion service<br/>spg/runtime/fusion_main.py"]
    E["Edge runtime<br/>VisionIngest + L3 (unchanged)"]
  end
  F -- "zone/1/vision<br/>contract v1, floor frame" --> E
  F -- "zone/1/vision/map<br/>birds, groups, coverage" --> APP["App / log"]
```

1. **Calibration (once per camera).** A homography maps that camera's pixels to the floor. The point of a
   bird that touches the floor (box centre for an overhead camera, bottom centre for an angled one)
   lands at its true position in metres, whatever camera saw it.
2. **Coverage.** From the calibration, each floor cell knows which cameras see it: none (blind), one, or
   several (overlap). A camera that goes silent or reports a bad image turns its area blind, never empty.
3. **One id per bird** (`association.py`). Each camera's local ids are linked to global ids:
   * an already-linked (camera, local id) stays on its global track;
   * a new local id joins the nearest global track that this camera does not see yet: the same bird seen
     by a second camera in an overlap, a bird walking from A into B, or a bird coming back out of a blind
     spot (the gate grows with the time it was out of sight, up to `reid_gate_max_m`);
   * two global tracks that stay together in an overlap, seen by different cameras, for `merge_frames`
     steps in a row are merged;
   * optimal matching (Hungarian), so in a dense group two birds do not swap.
4. **Hidden birds.** A track that disappears inside a camera's view is a missed detection and is dropped
   after `missed_forget_s`. A track that disappears into a blind area is kept as *hidden* at its last
   position for up to `hidden_forget_s`: the bird is most likely still there. There are never more tracks
   than the flock (+ tolerance).
5. **Crowds** (`crowding.py`), on the map, with every camera's birds at once:
   * groups of birds closer than `cluster_eps_m` (DBSCAN);
   * two groups facing each other across a blind gap no wider than `blind_bridge_m` count as one group:
     nothing proves the gap between them is empty;
   * a group's density is measured on the part of its disc a camera sees; its blind part is assumed
     filled at `blind_fill_frac` of that density. That is the **hidden estimate**, capped by the birds the
     flock size leaves unaccounted for;
   * a group is a crowd when it is denser than `density_ratio_on` × the flock's mean density; the flock is
     *gathering* when `gathering_share_on` of it is in crowds;
   * the place of the biggest crowd (corner, wall, centre, heat source, feeder...) gives the pattern
     (`gathering_corner`, `gathering_center`...) and a likely cause (`causes` in the config: cold,
     draught, feeding). Advisory only.
6. **Output.** A contract v1 message on the existing `zone/{z}/vision` topic, as if one camera saw the
   whole floor from above (1 px = 1 cm, `geometry.frame: floor_cm`). The edge's `VisionIngest` and L3 read
   it unchanged: huddling and at-walls are now computed on the whole floor, without duplicates. Its
   `fusion` block carries the analysis, and each camera's own verdict (`single_camera_views`), so the
   "why" can show what fusion added.

## The example, simulated

`edge/scenarios/multicam/house_seam_huddle.yaml`: a 12 × 8 m house section, 60 birds, A and B overhead on
the north half with a 1.2 m overlap, C angled from the south wall, a 0.8 m strip that nobody sees, and the
NE corner hidden behind the heater hood. 36 birds huddle on the A | B seam, mostly in the blind strip.

```
edge/.venv/Scripts/python -m spg.sim.multicam
```

```
each camera alone (no map, no other camera):
  A: sees  20 birds, largest group   0, share in crowds 0.00 -> no gathering
  B: sees  13 birds, largest group   0, share in crowds 0.00 -> no gathering
  C: sees  14 birds, largest group   5, share in crowds 0.08 -> no gathering

fused: 47 detections -> 38 unique birds (9 duplicates seen by two cameras), 0 hidden tracks,
       ~14 estimated in blind areas; coverage 79%
  crowd of ~28 at center [6.019, 4.379]: 14 seen (per camera {'A': 7, 'B': 7, 'C': 7}),
       14 estimated in 1.37 m2 blind
  pattern: gathering_center, share 0.47, likely cause: cold
```

Each camera alone: no gathering. Together: 47 % of the flock huddles in the centre, likely cold. The
9 birds in the overlap are counted once, each with one global id linked to both cameras' local ids.

## Messages

| Topic | From → to | What |
|---|---|---|
| `farm/{f}/zone/{z}/vision/cam/{id}` | each camera → fusion | contract v1 + `camera: "{id}"`; needs `detections` and `frame_wh` |
| `farm/{f}/zone/{z}/vision` | fusion → edge | contract v1 in the floor frame, + `geometry` and `fusion` (schema: `shared/schemas/vision.schema.json`) |
| `farm/{f}/zone/{z}/vision/map` | fusion → app, log (retained) | birds `{id, xy_m, cameras, links, state}`, groups, coverage grid, cameras online |

MQTT users (`edge/mosquitto/acl`): cameras publish with `vision`, the fusion runs as `fusion`. With a single
camera nothing changes: it keeps publishing straight on `zone/{z}/vision`.

Other details:
* **Health alerts.** The same bird flagged by two cameras is one alert under its global id. It keeps the
  camera's box, `camera` and `frame_wh`, so the clip is still cut from the right picture.
* **Flock count check.** Too many birds is still a wrong picture. Too few is allowed in proportion to the
  blind area (`VisionIngest._count_ok`).
* **Camera hub.** `backend/edge_api/camera.py` never draws the fused floor boxes on a camera's picture.
* **Timing.** A fusion step runs as soon as every camera has sent a new frame, or every
  `timing.vision_period_s` at the latest: a dead camera never blocks the others. Camera clocks must be
  synchronised (NTP from the Pi); `bird_speed_m_s` widens the matching gate by the gap between frames.

## Setting up the cameras

1. Mount the cameras so that neighbouring views **overlap by at least one bird length** (~0.3 m for
   broilers): an overlap is how ids pass from one camera to the next. Avoid blind strips across the
   house; if you cannot, keep them narrower than `blind_bridge_m`.
2. Tape 4 to 6 markers on the floor of each view, spread out (not in a line), and measure each one from
   the NW corner of the zone. Click them in that camera's image. Write the pairs in `config/cameras.yaml`.
   An angled camera whose frame reaches above the horizon needs its floor footprint as `coverage_m`.
3. Draw the occlusions (`occlusions_m`: what is in a camera's frame but hidden, e.g. behind a hood) and the
   named areas (heater, feeders, drinkers, doors, inlets).
4. Check: `edge/.venv/Scripts/python edge/tools/calibrate_cameras.py`. Re-measure any marker above 3 cm.
   The map shows the blind areas: the named areas that are blind are listed.
5. Set `multicam.enabled: true`, point each camera's publisher at `zone/{z}/vision/cam/{id}`, and start
   `python -m spg.runtime.fusion_main --user fusion --password ...` on the Pi.

## Limits

* The parameters are provisional, like the rest of the vision thresholds: calibrate them on real footage
  (Gate 2). `cluster_eps_m` and `min_cluster_birds` depend on the birds' age.
* The hidden estimate assumes a group continues into the blind area with the density seen at its edge.
  It is reported as an estimate and capped by the flock size, never invented beyond it.
* A bird that stays in a blind area longer than `hidden_forget_s` is forgotten, and a bird that comes out
  of a blind area far from where it went in gets a new id. The count cap prevents double counting.
* Identity across cameras relies on position only (no appearance features). Good enough for counting and
  crowding; for following one sick bird across a whole house, add re-identification features later.
* Tested in simulation (`edge/tests/test_multicam.py`) and on real footage: 4 synchronised cameras on
  a 130-bird pen (MVBroTrack sample 1). Duplicates are removed (~203 camera boxes become ~108 unique
  birds, 94 % precision, 7 cm mean error), but identity over time is weaker (1.5 global ids per bird
  over 30 s), and that clip has no huddle and no bird entering a blind area. See
  [`cv-feasibility/results/multicam-fusion-mvbrotrack.md`](../cv-feasibility/results/multicam-fusion-mvbrotrack.md).
