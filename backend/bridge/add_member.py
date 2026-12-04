"""Give an app account access to the farm: farms/{farm}.members[uid] = "farmer" (or "team").

    python -m bridge.add_member --email farmer@example.com                  # secrets/firebase-key.json
    python -m bridge.add_member --email farmer@example.com --key <path> --role team
    python -m bridge.add_member --list

The account must exist first: create it once by signing up in the app (email + password), or in the
Firebase console (Authentication > Users > Add user). Roles are written only with the admin key
(firestore.rules), so run this where the bridge's key is, normally on the Pi. Existing members are
kept. The bridge reads members' phone tokens for pushes, so the new member gets alerts at its next
sign-in on the phone.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from spg.config import Config

from .check_key import DEFAULT_KEY, problems


def main() -> None:
    ap = argparse.ArgumentParser(description="Add an app account to the farm's members")
    ap.add_argument("--email", help="the account's sign-in email")
    ap.add_argument("--role", choices=["farmer", "team"], default="farmer",
                    help="farmer: acknowledges alerts and controls the fan; team: read and confirm only")
    ap.add_argument("--key", type=Path, default=DEFAULT_KEY)
    ap.add_argument("--list", action="store_true", help="only print the current members")
    a = ap.parse_args()
    if not a.list and not a.email:
        ap.error("give --email, or --list")

    cfg = Config.load()
    project, farm = cfg.farm["cloud"]["project_id"], cfg.farm["farm_id"]
    found = problems(a.key, project)
    if found:
        sys.exit("KEY NOT OK:\n  - " + "\n  - ".join(found))

    import firebase_admin
    from firebase_admin import auth, credentials, firestore

    app = firebase_admin.initialize_app(credentials.Certificate(str(a.key)), {"projectId": project})
    ref = firestore.client(app).document(f"farms/{farm}")
    members = (ref.get(timeout=15).to_dict() or {}).get("members", {})

    if not a.list:
        try:
            user = auth.get_user_by_email(a.email, app=app)
        except auth.UserNotFoundError:
            sys.exit(f"no account {a.email} in project {project}: sign up in the app first "
                     f"(or Firebase console > Authentication > Add user), then run this again")
        if members.get(user.uid) == a.role:
            print(f"{a.email} is already {a.role} of {farm}")
        else:
            ref.set({"members": {user.uid: a.role}}, merge=True)   # merge: the other members stay
            members[user.uid] = a.role
            print(f"{a.email} ({user.uid}) is now {a.role} of {farm}")

    print(f"members of {farm}:")
    for uid, role in members.items():
        try:
            who = auth.get_user(uid, app=app).email or "(no email)"
        except auth.UserNotFoundError:
            who = "(account deleted)"
        print(f"  {role:7} {who}  {uid}")


if __name__ == "__main__":
    main()
