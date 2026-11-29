"""Label pilot bird windows for panting: export a labelling session, then import the labels.

  export   windows.npz (from pilot_twin.py --save-windows) -> index.html, one self-contained file
           (images embedded; about 30 kB per window). Open index.html in a browser: each window plays as a short loop of the bird
           (0.84 s, 8 frames). Keys: P panting, N not panting, U unclear (head hidden, too small),
           left/right to move. Labels stay in the browser; "Export CSV" saves labels.csv.
           The sample mixes random windows (so missed panting is found) with the model's highest scores
           (so its false alarms are found). Scores are NEVER shown to the labeller.
  import   labels.csv -> windows_labelled.npz (labels 1 / 0; unclear stays unlabelled) for
           panting_train.py --finetune, and episodes.csv (bird,start,end of consecutive panting
           windows) for twin_forecast.py --labels.

    python cv-feasibility/scripts/label_windows.py export results/pilot_twin/day1/windows.npz --n 400
    python cv-feasibility/scripts/label_windows.py import results/pilot_twin/day1/windows.npz labels.csv

Two people should label the same session independently; `agree` reports their agreement (Cohen's
kappa) before the labels are used.
    python cv-feasibility/scripts/label_windows.py agree labels_a.csv labels_b.csv
"""
from __future__ import annotations

import argparse
import csv
import json
import random
from pathlib import Path

import numpy as np

HTML = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Panting labelling</title>
<style>
:root{--bg:#f6f8f7;--fg:#13201c;--mut:#5a6b66;--line:#dce4e1;--p:#b42318;--n:#0f766e;--u:#b45309}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,sans-serif}
main{max-width:1100px;margin:0 auto;padding:20px 16px;display:grid;gap:16px}
h1{font-size:1.2rem;margin:0}.bar{display:flex;gap:12px;flex-wrap:wrap;align-items:center}
.mut{color:var(--mut)}canvas{width:384px;height:384px;image-rendering:pixelated;border:1px solid var(--line);border-radius:8px;background:#000}
.view{display:flex;gap:16px;flex-wrap:wrap;align-items:flex-start}img.strip{max-width:100%;border:1px solid var(--line);border-radius:6px}
button{font:inherit;padding:8px 14px;border-radius:8px;border:1px solid var(--line);background:#fff;cursor:pointer}
button:focus-visible{outline:3px solid #2563eb}.lab{font-weight:700;padding:4px 10px;border-radius:6px}
.P{background:#fbe3e0;color:var(--p)}.N{background:#d5eeea;color:var(--n)}.U{background:#fcebd5;color:var(--u)}
kbd{border:1px solid var(--line);border-bottom-width:2px;border-radius:4px;padding:0 5px;background:#fff}
</style></head><body><main>
<h1>Panting labelling <span class="mut" id="sess"></span></h1>
<div class="bar"><span id="pos"></span><span id="cur" class="lab"></span><span class="mut" id="meta"></span></div>
<div class="view"><canvas id="cv" width="112" height="112"></canvas>
<div style="display:grid;gap:10px;max-width:640px">
<p>Is this bird <b>panting</b> (beak open, fast rhythmic breathing, often wings held away from the body)?</p>
<div class="bar"><button data-l="P"><kbd>P</kbd> Panting</button><button data-l="N"><kbd>N</kbd> Not panting</button>
<button data-l="U"><kbd>U</kbd> Unclear</button></div>
<div class="bar"><button id="prev">&larr; Previous</button><button id="next">Next &rarr;</button>
<button id="nextun">Next unlabelled</button><button id="exp">Export CSV</button></div>
<p class="mut" id="count"></p><p class="mut">Unclear = head hidden, bird too small, blurred, or another bird covering it.
Label what you see in these 0.84 s only.</p></div></div>
<img class="strip" id="strip" alt="8 frames of the bird over 0.84 s">
</main><script>
const M=__MANIFEST__;const KEY="label_"+M.session;let L={};try{L=JSON.parse(localStorage.getItem(KEY)||"{}")}catch(e){}
let i=0;const cv=document.getElementById("cv"),cx=cv.getContext("2d"),S=112;let img=new Image(),f=0;
function save(){try{localStorage.setItem(KEY,JSON.stringify(L))}catch(e){}}
function show(){const w=M.items[i];img=new Image();img.src=w.file;document.getElementById("strip").src=w.file;
document.getElementById("pos").textContent=(i+1)+" / "+M.items.length;const l=L[w.id]||"";const c=document.getElementById("cur");
c.textContent=l?{P:"Panting",N:"Not panting",U:"Unclear"}[l]:"not labelled";c.className="lab "+l;
document.getElementById("meta").textContent="bird "+w.bird+" · "+w.time;
const n=Object.keys(L).length;document.getElementById("count").textContent=n+" labelled, "+(M.items.length-n)+" left";}
setInterval(()=>{if(img.complete&&img.naturalWidth){cx.drawImage(img,f*S,0,S,S,0,0,S,S);f=(f+1)%8}},120);
function lab(l){L[M.items[i].id]=l;save();if(i<M.items.length-1)i++;show()}
document.querySelectorAll("[data-l]").forEach(b=>b.onclick=()=>lab(b.dataset.l));
document.getElementById("prev").onclick=()=>{if(i>0)i--;show()};document.getElementById("next").onclick=()=>{if(i<M.items.length-1)i++;show()};
document.getElementById("nextun").onclick=()=>{const j=M.items.findIndex(w=>!L[w.id]);if(j>=0){i=j;show()}};
document.addEventListener("keydown",e=>{const k=e.key.toUpperCase();if("PNU".includes(k)&&k.length===1)lab(k);
if(e.key==="ArrowLeft"&&i>0){i--;show()}if(e.key==="ArrowRight"&&i<M.items.length-1){i++;show()}});
document.getElementById("exp").onclick=()=>{let s="window_id,label\n";for(const w of M.items)if(L[w.id])s+=w.id+","+L[w.id]+"\n";
const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([s],{type:"text/csv"}));a.download="labels_"+M.session+".csv";a.click()};
document.getElementById("sess").textContent="· "+M.session;show();
</script></body></html>"""


def export(npz: str, out: str | None, n: int, seed: int) -> Path:
    import cv2
    d = np.load(npz, allow_pickle=True)
    N = len(d["jpgs"])
    rng = random.Random(seed)
    idx = list(range(N))
    if n and n < N:
        scores = d["score"] if "score" in d.files else np.full(N, np.nan)
        has = np.isfinite(scores)
        top = [int(k) for k in np.argsort(-np.nan_to_num(scores, nan=-1))[: n // 2]] if has.any() else []
        rest = [k for k in idx if k not in set(top)]
        pick = top + rng.sample(rest, n - len(top))
    else:
        pick = idx
    rng.shuffle(pick)                              # blind: model-picked and random windows are mixed
    session = Path(npz).parent.name
    folder = Path(out or Path(npz).parent / "label_session")
    folder.mkdir(parents=True, exist_ok=True)
    items = []
    import base64
    for k in pick:
        crops = [cv2.resize(cv2.imdecode(np.frombuffer(b, np.uint8), cv2.IMREAD_COLOR), (112, 112),
                            interpolation=cv2.INTER_AREA) for b in d["jpgs"][k]]
        # images are embedded: index.html is one self-contained file you can send to a second labeller
        name = "data:image/jpeg;base64," + base64.b64encode(
            cv2.imencode(".jpg", np.hstack(crops), [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()).decode()
        t = float(d["t"][k]) if "t" in d.files else float(d["frames"][k]) / 25
        items.append({"id": int(k), "file": name, "bird": str(d["birds"][k]) if "birds" in d.files else str(d["tracks"][k]),
                      "time": __import__("datetime").datetime.utcfromtimestamp(t).strftime("%Y-%m-%d %H:%M:%S UTC")})
    manifest = {"session": session, "source": str(npz), "items": items}
    (folder / "index.html").write_text(HTML.replace("__MANIFEST__", json.dumps(manifest)), encoding="utf-8")
    print(f"{len(items)} windows -> {folder / 'index.html'}")
    return folder


def read_labels(path: str) -> dict[int, str]:
    with open(path, newline="", encoding="utf-8") as f:
        return {int(r["window_id"]): r["label"].strip().upper() for r in csv.DictReader(f) if r.get("label")}


def import_labels(npz: str, labels_csv: str) -> Path:
    d = dict(np.load(npz, allow_pickle=True))
    lab = read_labels(labels_csv)
    y = d["labels"].copy()
    acts = d["actions"].copy().astype(object)
    for k, l in lab.items():
        if l == "P":
            y[k], acts[k] = 1, "panting"
        elif l == "N":
            y[k], acts[k] = 0, "not_panting"
        else:
            acts[k] = "unclear"
    d["labels"], d["actions"] = y, np.array(acts, dtype=str)
    out = Path(npz).with_name("windows_labelled.npz")
    np.savez(out, **d)
    # episodes for twin_forecast.py --labels: consecutive panting windows of one bird (1 s apart, or 2 s
    # when a window between them was not labelled)
    eps = []
    birds = d["birds"] if "birds" in d else d["tracks"].astype(str)
    t = d["t"] if "t" in d else d["frames"] / 25
    for b in sorted(set(birds)):
        ts = sorted(float(t[k]) for k in range(len(y)) if birds[k] == b and y[k] == 1)
        if not ts:
            continue
        s0 = prev = ts[0]
        for x in ts[1:]:
            if x - prev > 2.5:
                eps.append((b, s0, prev + 1))
                s0 = x
            prev = x
        eps.append((b, s0, prev + 1))
    ep = Path(npz).with_name("episodes.csv")
    with open(ep, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["bird", "start", "end"])
        w.writerows(eps)
    n1, n0 = int((y == 1).sum()), int((y == 0).sum())
    print(f"{n1} panting, {n0} not panting, {sum(1 for l in lab.values() if l == 'U')} unclear -> {out}; "
          f"{len(eps)} episodes -> {ep}")
    return out


def agree(a_csv: str, b_csv: str) -> dict:
    a, b = read_labels(a_csv), read_labels(b_csv)
    both = sorted(set(a) & set(b))
    cats = ["P", "N", "U"]
    m = np.zeros((3, 3))
    for k in both:
        m[cats.index(a[k]), cats.index(b[k])] += 1
    n = m.sum()
    po = np.trace(m) / n if n else float("nan")
    pe = float((m.sum(0) * m.sum(1)).sum() / n ** 2) if n else float("nan")
    kappa = (po - pe) / (1 - pe) if n and pe < 1 else float("nan")
    res = {"windows_both": int(n), "agreement": round(float(po), 3), "cohen_kappa": round(float(kappa), 3),
           "confusion_rows_a_cols_b": {c: dict(zip(cats, m[i].astype(int).tolist())) for i, c in enumerate(cats)}}
    print(json.dumps(res, indent=1))
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export")
    e.add_argument("windows")
    e.add_argument("--out")
    e.add_argument("--n", type=int, default=400, help="windows to label (0 = all)")
    e.add_argument("--seed", type=int, default=0)
    i = sub.add_parser("import")
    i.add_argument("windows")
    i.add_argument("labels")
    g = sub.add_parser("agree")
    g.add_argument("a")
    g.add_argument("b")
    a = ap.parse_args(argv)
    if a.cmd == "export":
        export(a.windows, a.out, a.n, a.seed)
    elif a.cmd == "import":
        import_labels(a.windows, a.labels)
    else:
        agree(a.a, a.b)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
