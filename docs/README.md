# 📚 Documentation

Start with **[system-overview.md](system-overview.md)**: the whole system on one page.

## 🏗️ How the system works

| Document | What it covers |
|---|---|
| [system-overview.md](system-overview.md) | The parts, how they talk, and what happens when one fails |
| [architecture.md](architecture.md) | Software architecture: MQTT topics, message schemas, roles (cited in code as `docs/architecture.md §N`) |
| [vision-contract.md](vision-contract.md) | The interface between the vision and the control agent |
| [multi-camera.md](multi-camera.md) | Several cameras fused into one map of the house |
| [camera.md](camera.md) | The app's Camera tab: what the vision shows, on the farm and away from it |
| [economics.md](economics.md) | Costs, payback, energy and welfare benefits (estimates) |

## 🎬 Run, demo and operate

| Document | What it covers |
|---|---|
| [HANDOVER.md](HANDOVER.md) | Install, test, deploy and demo every part, step by step |
| [DEMO_RUNBOOK.md](DEMO_RUNBOOK.md) | The jury demo on the printed-chick box |
| [USER_MANUAL.md](USER_MANUAL.md) | The farmer's manual, in English and Arabic |
| [bench_pc_bringup.md](bench_pc_bringup.md) | First bench with the PC as the edge box |
| [bench_gate1.md](bench_gate1.md) | Gate 1 checklist: the safety layer validated before any animal |
| [pi_subsystem_validation.md](pi_subsystem_validation.md) | The Raspberry Pi test plan (measured results are in [`../ERRATA.md`](../ERRATA.md) and `cv-feasibility/results/`) |

## 🔌 Hardware

| Folder | What is inside |
|---|---|
| [hardware/](hardware/) | Parts bought for the pilot pen ([parts_list.md](hardware/parts_list.md)), the shopping list with spares ([shopping_list.md](hardware/shopping_list.md)) and the wiring map |
| [wiring/](wiring/) | Wiring guide (in French), circuit drawings and the scripts that draw them, a Wokwi simulation |
| [prototype/](prototype/) | The demo box: parts list, Blender model, STL files, interactive 3D page |

## 🗂️ Design history

| Folder | What is inside |
|---|---|
| [design/](design/) | The early design documents (system architecture, pilot pen design, innovation brainstorm). They are dated snapshots: the code and the documents above describe the current system. |
| [diagrams/](diagrams/) | System architecture drawing, plus the illustrations of the innovation brainstorm |
| [demo_frames/](demo_frames/) | Frames from the live demo camera (printed chicks: spread, huddle, flipped chick) |
