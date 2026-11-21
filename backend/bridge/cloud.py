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

    # optional: member_tokens_by_lang(farm) -> {"en": [...], "ar": [...]}; without it every push is English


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
        return sorted({t for tokens in self.member_tokens_by_lang(farm).values() for t in tokens})

    def member_tokens_by_lang(self, farm: str) -> dict[str, list[str]]:
        """Each member's phones under the language they chose in the app (users/{uid}.lang)."""
        by_lang: dict[str, set[str]] = {}
        for uid in self._members(farm):
            snap = self._call(lambda u=uid: self.db.document(f"users/{u}").get(timeout=self.timeout))
            if snap.exists:
                d = snap.to_dict() or {}
                lang = d.get("lang") if d.get("lang") in ("en", "ar") else "en"
                by_lang.setdefault(lang, set()).update(d.get("fcm_tokens", []))
        # a phone shared by two members gets one push, in the first language found
        seen: set[str] = set()
        out: dict[str, list[str]] = {}
        for lang in sorted(by_lang):
            out[lang] = sorted(by_lang[lang] - seen)
            seen |= by_lang[lang]
        return out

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
