import sys, json
from ultralytics import YOLO
res = {}
for w in sys.argv[2:]:
    m = YOLO(w)
    for y in sys.argv[1].split(","):
        for conf in (0.001,):
            v = m.val(data=y, imgsz=640, batch=8, max_det=300, device="cpu", plots=False, verbose=False, workers=0)
            k = f"{w.split('/')[-1]}|{y.split('/')[-1]}"
            res[k] = dict(P=round(float(v.box.mp),3), R=round(float(v.box.mr),3), mAP50=round(float(v.box.map50),3), mAP50_95=round(float(v.box.map),3))
            print(k, res[k], flush=True)
json.dump(res, open(sys.argv[1].split(",")[0].replace(".yaml","")+"_res.json","w"), indent=1)
