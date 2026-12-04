"""Check the Firebase service-account key without printing any of it.

    python -m bridge.check_key                     # secrets/firebase-key.json at the repo root
    python -m bridge.check_key --key <path> --offline

Verifies that the file is a service-account key for the configured project, and that git ignores
it. Unless --offline is given, also reads the farm document to prove the key works.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from spg.config import Config

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_KEY = ROOT / "secrets" / "firebase-key.json"


def problems(key: Path, project: str) -> list[str]:
    """What is wrong with this key file; empty if it is fine. Never includes key material."""
    if not key.is_file():
        return [f"no file at {key}"]
    found: list[str] = []
    # only in a git checkout (on the Pi the files are copied, there is no repository to leak from)
    in_repo = subprocess.run(["git", "rev-parse", "--git-dir"], cwd=ROOT, capture_output=True).returncode == 0
    ignored = not in_repo or subprocess.run(["git", "check-ignore", "-q", str(key.resolve())],
                                            cwd=ROOT).returncode == 0
    if not ignored:
        found.append("git does NOT ignore this file: move it to secrets/ before doing anything else")
    try:
        doc = json.loads(key.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return found + ["not a readable JSON file"]
    if not isinstance(doc, dict) or doc.get("type") != "service_account" or "private_key" not in doc:
        found.append("not a service-account key (use Generate new private key, not google-services.json)")
    elif doc.get("project_id") != project:
        found.append(f"key is for project {doc.get('project_id')!r}, config expects {project!r}")
    return found


def main() -> None:
    ap = argparse.ArgumentParser(description="Check the Firebase service-account key")
    ap.add_argument("--key", type=Path, default=DEFAULT_KEY)
    ap.add_argument("--offline", action="store_true", help="skip the read from Firestore")
    a = ap.parse_args()
    cfg = Config.load()
    project = cfg.farm["cloud"]["project_id"]
    found = problems(a.key, project)
    if found:
        sys.exit("KEY NOT OK:\n  - " + "\n  - ".join(found))
    print(f"key file OK: project {project}, ignored by git")
    if a.offline:
        return
    import firebase_admin
    from firebase_admin import credentials, firestore

    app = firebase_admin.initialize_app(credentials.Certificate(str(a.key)), {"projectId": project})
    snap = firestore.client(app).document(f"farms/{cfg.farm['farm_id']}").get(timeout=15)
    members = len((snap.to_dict() or {}).get("members", {})) if snap.exists else 0
    print(f"Firestore reachable; farm document {'found, ' + str(members) + ' member(s)' if snap.exists else 'not created yet'}")


if __name__ == "__main__":
    main()
