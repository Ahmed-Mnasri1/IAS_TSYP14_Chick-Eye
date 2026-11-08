"""Firestore and FCM access behind small interfaces, so the bridge logic is testable offline."""
from __future__ import annotations

import logging
from typing import Callable, Protocol

from .outbox import CloudRejected, CloudUnavailable

log = logging.getLogger("spg.bridge")


class Cloud(Protocol):
    def set_doc(self, path: str, doc: dict) -> None: ...

    def update_doc(self, path: str, fields: dict) -> None: ...

    def member_role(self, farm: str, uid: str) -> str | None: ...

    def member_tokens(self, farm: str) -> list[str]: ...


class Messenger(Protocol):
    def send(self, tokens: list[str], title: str, body: str, data: dict[str, str]) -> int:
        """Returns how many devices accepted the push. CloudUnavailable if FCM cannot be reached."""


class LogMessenger:
    """No real push: used with the emulator, which has no FCM."""

    def send(self, tokens: list[str], title: str, body: str, data: dict[str, str]) -> int:
        log.info("push (not sent, no FCM on the emulator) to %d device(s): %s", len(tokens), title)
        return len(tokens)


class FcmMessenger:
    """Real FCM through firebase-admin (HTTP v1, service account). Needs a real Firebase project."""

    def __init__(self, app=None):
        self.app = app

    def send(self, tokens: list[str], title: str, body: str, data: dict[str, str]) -> int:
        from firebase_admin import exceptions, messaging

        if not tokens:
            return 0
        msg = messaging.MulticastMessage(
            tokens=tokens, data=data, notification=messaging.Notification(title=title, body=body),
            android=messaging.AndroidConfig(priority="high"))
        try:
            return messaging.send_each_for_multicast(msg, app=self.app).success_count
        except (exceptions.UnavailableError, exceptions.DeadlineExceededError,
                exceptions.InternalError, exceptions.UnknownError, OSError) as exc:
            raise CloudUnavailable(str(exc)) from exc


class FirestoreCloud:
    def __init__(self, client, timeout_s: float = 10.0):
        self.db, self.timeout = client, timeout_s

    def _call(self, fn: Callable):
        from google.api_core import exceptions as gx

        transient = (gx.ServiceUnavailable, gx.DeadlineExceeded, gx.InternalServerError, gx.TooManyRequests,
                     gx.Aborted, gx.Unauthenticated, gx.RetryError, gx.GatewayTimeout, OSError)
        try:
            return fn()
        except transient as exc:
            raise CloudUnavailable(repr(exc)) from exc
        except gx.GoogleAPICallError as exc:
            raise CloudRejected(repr(exc)) from exc

    def set_doc(self, path: str, doc: dict) -> None:
        self._call(lambda: self.db.document(path).set(doc, timeout=self.timeout))

    def update_doc(self, path: str, fields: dict) -> None:
        self._call(lambda: self.db.document(path).update(fields, timeout=self.timeout))

    def _members(self, farm: str) -> dict:
        snap = self._call(lambda: self.db.document(f"farms/{farm}").get(timeout=self.timeout))
        return (snap.to_dict() or {}).get("members", {}) if snap.exists else {}

    def member_role(self, farm: str, uid: str) -> str | None:
        return self._members(farm).get(uid)

    def member_tokens(self, farm: str) -> list[str]:
        tokens: list[str] = []
        for uid in self._members(farm):
            snap = self._call(lambda u=uid: self.db.document(f"users/{u}").get(timeout=self.timeout))
            if snap.exists:
                tokens.extend((snap.to_dict() or {}).get("fcm_tokens", []))
        return sorted(set(tokens))

    def watch_commands(self, farm: str, callback: Callable[[str, dict], None]):
        """Listener on pending commands. Firestore charges only for changes, unlike polling, which
        would use up the Spark read quota. The SDK reconnects by itself after an outage."""
        from google.cloud.firestore_v1.base_query import FieldFilter

        def on_snapshot(_docs, changes, _read_time):
            for c in changes:
                if c.type.name == "ADDED":
                    callback(c.document.id, c.document.to_dict())

        query = self.db.collection(f"farms/{farm}/commands").where(filter=FieldFilter("status", "==", "pending"))
        return query.on_snapshot(on_snapshot)
