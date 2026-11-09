// Launched by `npm run test:app` inside `firebase emulators:exec`. Starts the simulated farm and
// ChromeDriver, then runs the app's end-to-end test in Chrome. Needs CHROMEDRIVER: the path to a
// chromedriver.exe matching the installed Chrome.
import { spawn, spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const py = process.platform === "win32"
  ? path.join(root, "edge", ".venv", "Scripts", "python.exe")
  : path.join(root, "edge", ".venv", "bin", "python");
const chromedriver = process.env.CHROMEDRIVER;
if (!chromedriver) {
  console.error("Set CHROMEDRIVER to the path of a chromedriver matching the installed Chrome.");
  process.exit(2);
}

const rig = spawn(py, ["-m", "tests.app_e2e_rig"], { cwd: path.join(root, "backend"), stdio: ["ignore", "pipe", "inherit"] });
const driver = spawn(chromedriver, ["--port=4444"], { stdio: "ignore" });
const stop = () => { rig.kill(); driver.kill(); };

await new Promise((resolve, reject) => {
  rig.stdout.on("data", (d) => {
    process.stdout.write(d);
    if (d.toString().includes("RIG READY")) resolve();
  });
  rig.on("exit", (c) => reject(new Error(`rig exited with ${c}`)));
}).catch((e) => { console.error(e.message); stop(); process.exit(1); });

const r = spawnSync("flutter", ["drive", "--driver=test_driver/integration_test.dart",
  "--target=integration_test/app_e2e_test.dart", "-d", "web-server", "--browser-name=chrome", "--headless",
  "--dart-define=SPG_EMULATOR=true", "--dart-define=SPG_FIRESTORE_PORT=18085"],
  { cwd: path.join(root, "app"), stdio: "inherit", shell: true });
stop();
process.exit(r.status ?? 1);
