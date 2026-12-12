# Printed-chick poses (training data)

1,516 crops of the 3D-printed chicks seen by the demo box's Pi camera, sorted by pose:
`standing/` (652), `back/` (784) and `side/` (80). `compare.jpg` shows one of each.

They train the fallen-chick classifier used by the live demo:

```powershell
cd cv-feasibility
.venv-gpu/Scripts/python scripts/train_pose_classifier.py datasets/printed_chick_poses --out ../models/pose_cls
```

The model and its scores are in [`models/`](../../../models/) (`pose_cls.json`). These are printed
figures, not birds: the barn detector is trained on public farm datasets.
