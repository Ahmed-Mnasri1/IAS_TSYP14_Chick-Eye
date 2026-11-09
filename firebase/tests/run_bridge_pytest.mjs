// Launched by `npm run test:bridge` inside `firebase emulators:exec`, which sets
// FIRESTORE_EMULATOR_HOST. A Node launcher because emulators:exec uses cmd.exe on Windows.
import { spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const py = process.platform === "win32"
  ? path.join(root, "edge", ".venv", "Scripts", "python.exe")
  : path.join(root, "edge", ".venv", "bin", "python");
const r = spawnSync(py, ["-m", "pytest", "-q", "-p", "no:warnings", "tests/test_bridge_emulator.py", "--tb=short"],
  { cwd: path.join(root, "backend"), stdio: "inherit" });
process.exit(r.status ?? 1);
