"""The hosted accounts backend (beta): sign-up with a one-time invite code and a confirmed email, sign-in,
profile, device check-in and report upload.

It is a Supabase project: Postgres, Supabase Auth and Storage, spoken to over plain HTTPS with the standard
library (no SDK to bundle). The tables and rules are in backend/supabase/migrations; how to set the project up
is in docs/BETA_BACKEND.md.

Nothing here runs unless the build was given a backend address (BACKEND_URL + BACKEND_KEY in app/config.py).
Without one the app keeps its local-only account, exactly as before.

The key the app carries is the project's *publishable* key. It only lets the app reach the sign-in doors;
what a signed-in user may read or write is decided by the database's own rules. The admin (service) key is
never in the app.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from . import net

TIMEOUT = 15.0
REPORT_MAX_BYTES = 20 * 1024 * 1024           # the bucket's own limit (see the migration)


class BackendError(Exception):
    """Something the user can be told as-is. `code` says which case it is for the caller."""

    def __init__(self, message: str, code: str = "error"):
        super().__init__(message)
        self.code = code


class Offline(BackendError):
    """The server couldn't be reached at all (no internet, DNS, timeout). Callers fall back to the cached account."""

    def __init__(self, message: str = "Couldn't reach the DigMart server. Check your internet connection and try again."):
        super().__init__(message, "offline")


@dataclass
class Session:
    user_id: str = ""
    email: str = ""
    access_token: str = ""
    refresh_token: str = ""
    expires_at: float = 0.0                    # unix time the access token stops working
    confirmed: bool = False
    profile: dict = field(default_factory=dict)

    @property
    def fresh(self) -> bool:
        return bool(self.access_token) and time.time() < self.expires_at - 60


# What the auth server says -> what we tell the person. Anything else gets the generic line.
_AUTH_MESSAGES = {
    "invalid_credentials": ("Email or password doesn't match.", "bad_login"),
    "invalid_grant": ("Email or password doesn't match.", "bad_login"),
    "email_not_confirmed": ("Please confirm your email first: open the message we sent you and click the link.", "unconfirmed"),
    "user_already_exists": ("There's already an account with that email. Sign in instead.", "exists"),
    "email_exists": ("There's already an account with that email. Sign in instead.", "exists"),
    "weak_password": ("That password is too easy to guess. Use a longer one.", "weak_password"),
    "over_email_send_rate_limit": ("We've just sent you an email. Give it a minute, then try again.", "slow_down"),
    "over_request_rate_limit": ("Too many tries. Wait a minute, then try again.", "slow_down"),
    "email_address_invalid": ("That email address doesn't look right.", "bad_email"),
    "validation_failed": ("That email address doesn't look right.", "bad_email"),
    "signup_disabled": ("Sign-ups are closed right now.", "closed"),
    "user_banned": ("This account has been switched off. Contact us if you think that's a mistake.", "disabled"),
    "same_password": ("That's the password you already have.", "same_password"),
    "session_not_found": ("Please sign in again.", "signed_out"),
    "refresh_token_not_found": ("Please sign in again.", "signed_out"),
    "refresh_token_already_used": ("Please sign in again.", "signed_out"),
    "bad_jwt": ("Please sign in again.", "signed_out"),
}
INVITE_BAD = "That invite code isn't valid, or it has already been used."


class Backend:
    def __init__(self, url: str, key: str, opener=None):
        self.url = (url or "").rstrip("/")
        self.key = key or ""
        self._open = opener or net.urlopen

    @property
    def configured(self) -> bool:
        return self.url.startswith(("https://", "http://127.0.0.1", "http://localhost")) and bool(self.key)

    # ------------------------------------------------------------------ plumbing
    def _call(self, method: str, path: str, body=None, token: str = "", headers: dict | None = None, raw: bytes | None = None):
        if not self.configured:
            raise BackendError("This build isn't connected to the DigMart server.", "not_configured")
        h = {"apikey": self.key, "Authorization": f"Bearer {token or self.key}", "Accept": "application/json"}
        data = raw
        if raw is None and body is not None:
            data = json.dumps(body).encode("utf-8"); h["Content-Type"] = "application/json"
        h.update(headers or {})
        req = urllib.request.Request(self.url + path, data=data, method=method, headers=h)
        try:
            with self._open(req, timeout=TIMEOUT) as r:
                text = r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            raise self._error(e) from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise Offline() from None
        if not text.strip():
            return None
        try:
            return json.loads(text)
        except ValueError:
            return None

    @staticmethod
    def _error(e: urllib.error.HTTPError) -> BackendError:
        try:
            d = json.loads(e.read().decode("utf-8", "replace") or "{}")
        except ValueError:
            d = {}
        if not isinstance(d, dict):
            d = {}
        code = str(d.get("error_code") or d.get("code") or d.get("error") or "")
        text = str(d.get("msg") or d.get("message") or d.get("error_description") or "")
        if "invite_" in text or "invite_" in code:                          # raised by our own database rules
            return BackendError(INVITE_BAD, "invite")
        if code in _AUTH_MESSAGES:
            return BackendError(*_AUTH_MESSAGES[code])
        low = text.lower()
        if "not confirmed" in low:
            return BackendError(*_AUTH_MESSAGES["email_not_confirmed"])
        if "invalid login" in low:
            return BackendError(*_AUTH_MESSAGES["invalid_credentials"])
        if "already registered" in low:
            return BackendError(*_AUTH_MESSAGES["user_already_exists"])
        if e.code == 429:
            return BackendError(*_AUTH_MESSAGES["over_request_rate_limit"])
        if e.code in (401, 403):
            return BackendError("Please sign in again.", "signed_out")
        if e.code >= 500:
            return BackendError("The DigMart server had a problem. Try again in a minute.", "server")
        return BackendError("That didn't work. Try again in a minute.", "error")

    @staticmethod
    def _session(d: dict) -> Session:
        u = d.get("user") or {}
        return Session(user_id=str(u.get("id") or ""), email=str(u.get("email") or ""),
                       access_token=str(d.get("access_token") or ""), refresh_token=str(d.get("refresh_token") or ""),
                       expires_at=time.time() + float(d.get("expires_in") or 0),
                       confirmed=bool(u.get("email_confirmed_at") or u.get("confirmed_at")))

    # ------------------------------------------------------------------ sign-up / sign-in
    def invite_ok(self, code: str) -> bool:
        return bool(self._call("POST", "/rest/v1/rpc/check_invite", {"code": code}))

    def sign_up(self, name: str, email: str, password: str, invite: str) -> str:
        """Create the account. Returns the new user's id ("" if the server won't say). The person must then
        click the link in the confirmation email before sign_in works."""
        if not self.invite_ok(invite):
            raise BackendError(INVITE_BAD, "invite")
        try:
            d = self._call("POST", "/auth/v1/signup", {"email": email, "password": password,
                                                       "data": {"name": name, "invite_code": invite}}) or {}
        except BackendError as e:
            if e.code == "server":                 # the invite went between the check and the sign-up (someone else used it)
                if not self._still_ok(invite):
                    raise BackendError(INVITE_BAD, "invite") from None
            raise
        u = d.get("user") if isinstance(d.get("user"), dict) else d
        # For an email that is already registered and confirmed the server answers as if it worked but creates
        # nothing (so strangers can't test which emails have accounts): no identities, and the invite is still unused.
        if isinstance(u.get("identities"), list) and not u["identities"]:
            raise BackendError(*_AUTH_MESSAGES["user_already_exists"])
        return str(u.get("id") or "")

    def _still_ok(self, invite: str) -> bool:
        try:
            return self.invite_ok(invite)
        except BackendError:
            return True

    def sign_in(self, email: str, password: str) -> Session:
        s = self._session(self._call("POST", "/auth/v1/token?grant_type=password", {"email": email, "password": password}) or {})
        if not s.access_token:
            raise BackendError(*_AUTH_MESSAGES["invalid_credentials"])
        s.confirmed = True                          # the server only signs in confirmed emails (the project requires it)
        return s

    def refresh(self, refresh_token: str) -> Session:
        s = self._session(self._call("POST", "/auth/v1/token?grant_type=refresh_token", {"refresh_token": refresh_token}) or {})
        if not s.access_token:
            raise BackendError("Please sign in again.", "signed_out")
        s.confirmed = True
        return s

    def sign_out(self, s: Session) -> None:
        try:
            self._call("POST", "/auth/v1/logout?scope=local", token=s.access_token)
        except BackendError:
            pass                                    # signing out locally is what matters

    def resend_confirmation(self, email: str) -> None:
        self._call("POST", "/auth/v1/resend", {"type": "signup", "email": email})

    def send_password_reset(self, email: str) -> None:
        self._call("POST", "/auth/v1/recover", {"email": email})

    def change_password(self, s: Session, new_password: str) -> None:
        self._call("PUT", "/auth/v1/user", {"password": new_password}, token=s.access_token)

    def change_email(self, s: Session, email: str) -> None:
        """The server emails the new address; the change takes effect when that link is clicked."""
        self._call("PUT", "/auth/v1/user", {"email": email}, token=s.access_token)

    # ------------------------------------------------------------------ profile, devices, reports
    def profile(self, s: Session) -> dict:
        rows = self._call("GET", "/rest/v1/profiles?select=name,dj_name,bio,plan,disabled,email&id=eq."
                          + urllib.parse.quote(s.user_id), token=s.access_token) or []
        return rows[0] if rows else {}

    def update_profile(self, s: Session, name: str, dj_name: str, bio: str) -> None:
        self._call("PATCH", "/rest/v1/profiles?id=eq." + urllib.parse.quote(s.user_id),
                   {"name": name, "dj_name": dj_name, "bio": bio}, token=s.access_token, headers={"Prefer": "return=minimal"})

    def request_deletion(self, s: Session) -> None:
        self._call("PATCH", "/rest/v1/profiles?id=eq." + urllib.parse.quote(s.user_id),
                   {"delete_requested_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())},
                   token=s.access_token, headers={"Prefer": "return=minimal"})

    def check_in(self, s: Session, device_id: str, platform: str, app_version: str) -> dict:
        return self._call("POST", "/rest/v1/rpc/check_in", {"device_id": device_id, "platform": platform,
                                                           "app_version": app_version}, token=s.access_token) or {}

    def send_report(self, s: Session, zip_path: Path, kind: str, note: str, device_id: str, platform: str, app_version: str) -> str:
        """Upload a report zip into the user's own folder and file a row for it. Returns the stored path."""
        data = Path(zip_path).read_bytes()
        if len(data) > REPORT_MAX_BYTES:
            raise BackendError("That report is too big to send.", "too_big")
        name = f"{s.user_id}/{time.strftime('%Y%m%d-%H%M%S', time.gmtime())}-{kind}-{Path(zip_path).stem[-24:]}.zip"
        self._call("POST", "/storage/v1/object/reports/" + urllib.parse.quote(name), token=s.access_token, raw=data,
                   headers={"Content-Type": "application/zip", "x-upsert": "false"})
        self._call("POST", "/rest/v1/reports", {"kind": kind, "note": note[:4000], "app_version": app_version,
                                                "platform": platform, "device_id": device_id, "file_path": name},
                   token=s.access_token, headers={"Prefer": "return=minimal"})
        return name
