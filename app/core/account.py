"""The user's account.

Two modes, chosen by the build (see app/core/backend.py):
  - local only (no backend address): name, email and a salted password hash on this machine. As before.
  - hosted (beta): the account lives on the DigMart server. Sign-up needs a one-time invite code and a
    confirmed email. What is kept here is a cached copy, so the app still opens with no internet.

The password is never stored, only a salted PBKDF2 hash (for offline sign-in). The sign-in token that keeps a
hosted session alive goes in the credential vault, not in the database. Billing is deliberately absent.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import sys
from dataclasses import dataclass, field, asdict

from ..storage.db import Database
from .backend import Backend, BackendError, Offline, Session

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD = 10
MAX_PASSWORD = 256
BIO_MAX = 200


class AccountError(ValueError):
    """Shown to the user as-is."""


@dataclass
class Account:
    name: str = ""
    email: str = ""
    dj_name: str = ""
    bio: str = ""
    created_at: str = ""
    password_hash: str = ""                   # "pbkdf2$<iterations>$<salt hex>$<hash hex>"
    extra: dict = field(default_factory=dict)  # room for the backend's fields later

    @property
    def initials(self) -> str:
        parts = [p for p in self.name.split() if p]
        return "".join(p[0] for p in parts[:2]).upper() or (self.email[:1].upper() if self.email else "?")

    @property
    def display_name(self) -> str:
        return self.dj_name or self.name or self.email


ITERATIONS = 600_000            # OWASP's figure for PBKDF2-HMAC-SHA256; older hashes are upgraded at sign-in


def _hash(password: str, salt: bytes | None = None, iterations: int = ITERATIONS) -> str:
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"pbkdf2${iterations}${salt.hex()}${digest.hex()}"


def _verify(password: str, stored: str) -> bool:
    try:
        _, iters, salt, digest = stored.split("$")
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), int(iters))
        return hmac.compare_digest(candidate.hex(), digest)
    except (ValueError, AttributeError):
        return False


def _iterations(stored: str) -> int:
    try:
        return int(stored.split("$")[1])
    except (IndexError, ValueError, AttributeError):
        return 0


class AccountStore:
    KEY = "account"
    TOKEN = "account_refresh_token"           # in the credential vault
    DEVICE = "device_id"

    def __init__(self, db: Database, backend: Backend | None = None, creds=None):
        self.db = db
        self.backend = backend
        self.creds = creds
        self._session: Session | None = None

    # hosted mode ---------------------------------------------------------------------------
    @property
    def hosted(self) -> bool:
        """True when this build talks to the DigMart server (needs somewhere safe to keep the sign-in token too)."""
        return bool(self.backend and self.backend.configured and self.creds is not None)

    @property
    def pending(self) -> bool:
        """Signed up, but the email isn't confirmed yet."""
        a = self.load()
        return bool(self.hosted and a and a.extra.get("pending"))

    def must_sign_in(self) -> bool:
        """Hosted builds only open for an account the server knows and a session that is still good.
        A local-only account from before the beta has to register (with an invite) once."""
        if not self.hosted:
            return self.load() is None
        a = self.load()
        return not a or not a.extra.get("uid") or bool(a.extra.get("pending")) or not self.creds.get(self.TOKEN)

    def device_id(self) -> str:
        """A random id for this install (not tied to the hardware), so the server can tell installs apart."""
        return self.creds.get_or_create(self.DEVICE, lambda: secrets.token_hex(16)) if self.creds else ""

    def session(self) -> Session | None:
        """A working server session, renewed quietly when needed. None when offline or signed out."""
        if not self.hosted:
            return None
        if self._session and self._session.fresh:
            return self._session
        token = self.creds.get(self.TOKEN)
        if not token:
            return None
        try:
            self._keep(self.backend.refresh(token))
        except Offline:
            return None
        except BackendError as e:
            if e.code in ("signed_out", "disabled", "bad_login"):
                self.creds.delete(self.TOKEN)           # the server ended it: the sign-in page is next
            self._session = None
            return None
        return self._session

    def _keep(self, s: Session) -> None:
        self._session = s
        if s.refresh_token:
            self.creds.set(self.TOKEN, s.refresh_token)   # the server hands out a new one each time

    def _cache(self, s: Session, password: str, name: str = "") -> Account:
        """Save the local copy of a hosted account after a good sign-in."""
        try:
            p = self.backend.profile(s)
        except BackendError:
            p = {}
        if p.get("disabled"):
            self.sign_out()
            raise AccountError("This account has been switched off. Contact us if you think that's a mistake.")
        old = self.load()
        same = old if old and old.email == (s.email or "").lower() else None
        from ..storage.db import now
        a = Account(name=p.get("name") or name or (same.name if same else ""), email=(p.get("email") or s.email).lower(),
                    dj_name=p.get("dj_name") or (same.dj_name if same else ""), bio=p.get("bio") or (same.bio if same else ""),
                    created_at=same.created_at if same else now(), password_hash=_hash(password),
                    extra={"uid": s.user_id, "plan": p.get("plan") or "beta"})
        self.save(a)
        self._keep(s)
        if same and (a.dj_name, a.bio) != (p.get("dj_name") or "", p.get("bio") or ""):
            try:                                             # a profile written before the beta: the server gets it now
                self.backend.update_profile(s, a.name, a.dj_name, a.bio)
            except BackendError:
                pass
        return a

    def resend_confirmation(self) -> None:
        a = self.load()
        if not (self.hosted and a):
            return
        try:
            self.backend.resend_confirmation(a.email)
        except BackendError as e:
            raise AccountError(str(e)) from None

    def send_password_reset(self, email: str) -> None:
        email = email.strip().lower()
        if not _EMAIL.match(email):
            raise AccountError("Type your email address first.")
        if not self.hosted:
            raise AccountError("This build keeps your account on this computer only, so there is nothing to email.")
        try:
            self.backend.send_password_reset(email)
        except BackendError as e:
            raise AccountError(str(e)) from None

    def sign_out(self) -> None:
        if self.hosted:
            if self._session:
                self.backend.sign_out(self._session)
            self.creds.delete(self.TOKEN)
        self._session = None

    def check_in(self, app_version: str) -> dict:
        """Tell the server this install is alive (hosted only; quiet when offline). Returns what the server said,
        e.g. {"plan": "beta", "disabled": False}. A switched-off account is signed out here."""
        s = self.session()
        if not s:
            return {}
        try:
            d = self.backend.check_in(s, self.device_id(), sys.platform, app_version)
        except BackendError:
            return {}
        if d.get("disabled"):
            self.sign_out()
        elif d.get("plan"):
            a = self.load()
            if a and a.extra.get("plan") != d["plan"]:
                a.extra["plan"] = d["plan"]; self.save(a)
        return d

    def send_report(self, zip_path, kind: str, note: str, app_version: str) -> bool:
        """Upload a report zip to the server. False when there is no server, no session or no connection."""
        s = self.session()
        if not s:
            return False
        try:
            self.backend.send_report(s, zip_path, kind, note, self.device_id(), sys.platform, app_version)
        except (BackendError, OSError):
            return False
        return True

    def load(self) -> Account | None:
        d = self.db.load_settings().get(self.KEY)
        return Account(**{k: v for k, v in d.items() if k in Account.__dataclass_fields__}) if d else None

    def save(self, a: Account) -> None:
        self.db.save_settings({self.KEY: asdict(a)})

    # sign-up / sign-in ---------------------------------------------------------------------
    def sign_up(self, name: str, email: str, password: str, invite: str = "") -> Account:
        """Local build: the account exists at once. Hosted build: needs an unused invite code, and the account is
        `pending` until the person clicks the link in the confirmation email and signs in."""
        name, email = name.strip(), email.strip().lower()
        if not name:
            raise AccountError("Please enter your name.")
        if not _EMAIL.match(email):
            raise AccountError("That email address doesn't look right.")
        if not MIN_PASSWORD <= len(password) <= MAX_PASSWORD:
            raise AccountError(f"Use between {MIN_PASSWORD} and {MAX_PASSWORD} characters for your password.")
        from ..storage.db import now
        extra = {}
        if self.hosted:
            if not invite.strip():
                raise AccountError("Enter your invite code. The beta is by invitation.")
            try:
                uid = self.backend.sign_up(name, email, password, invite.strip())
            except BackendError as e:
                raise AccountError(str(e)) from None
            extra = {"uid": uid, "pending": True}
        old = self.load()                                    # a local-only account from before the beta keeps its profile
        keep = old if old and not old.extra.get("uid") else None
        a = Account(name=name, email=email, dj_name=keep.dj_name if keep else "", bio=keep.bio if keep else "",
                    created_at=keep.created_at if keep else now(), password_hash=_hash(password), extra=extra)
        self.save(a)
        return a

    def sign_in(self, email: str, password: str) -> Account:
        email = email.strip().lower()
        if len(password) > MAX_PASSWORD:
            raise AccountError("Email or password doesn't match.")
        a = self.load()
        if self.hosted:
            try:
                s = self.backend.sign_in(email, password)
            except Offline as e:
                # no internet: the cached copy lets a known, confirmed user in; the session is renewed later
                if a and a.email == email and a.extra.get("uid") and not a.extra.get("pending") \
                        and self.creds.get(self.TOKEN) and _verify(password, a.password_hash):
                    return a
                raise AccountError(str(e)) from None
            except BackendError as e:
                raise AccountError(str(e)) from None
            return self._cache(s, password, name=a.name if a and a.email == email else "")
        if not a or a.email != email or not _verify(password, a.password_hash):
            raise AccountError("Email or password doesn't match.")
        if _iterations(a.password_hash) < ITERATIONS:          # made with fewer rounds: re-hash now we know it
            a.password_hash = _hash(password)
            self.save(a)
        return a

    def change_password(self, current: str, new: str) -> None:
        a = self.load()
        if not a or not _verify(current, a.password_hash):
            raise AccountError("Your current password doesn't match.")
        if not MIN_PASSWORD <= len(new) <= MAX_PASSWORD:
            raise AccountError(f"Use between {MIN_PASSWORD} and {MAX_PASSWORD} characters for your new password.")
        if self.hosted:
            self._push(lambda s: self.backend.change_password(s, new))
        a.password_hash = _hash(new)
        self.save(a)

    def _push(self, call) -> None:
        """Make a change on the server first; if that can't happen, nothing changes here either."""
        s = self.session()
        if not s:
            raise AccountError("You need to be online to change this. Check your connection and try again.")
        try:
            call(s)
        except BackendError as e:
            raise AccountError(str(e)) from None

    def update_profile(self, name: str, dj_name: str, bio: str, email: str) -> Account:
        a = self.load()
        if not a:
            raise AccountError("No account yet.")
        name, email = name.strip(), email.strip().lower()
        if not name:
            raise AccountError("Please enter your name.")
        if not _EMAIL.match(email):
            raise AccountError("That email address doesn't look right.")
        if len(bio) > BIO_MAX:
            raise AccountError(f"Keep your bio under {BIO_MAX} characters.")
        if self.hosted:
            self._push(lambda s: self.backend.update_profile(s, name, dj_name.strip(), bio.strip()))
            if email != a.email:
                # the server emails the new address; it only becomes the sign-in email once that link is clicked
                self._push(lambda s: self.backend.change_email(s, email))
                a.extra["new_email"] = email
                email = a.email
        a.name, a.dj_name, a.bio, a.email = name, dj_name.strip(), bio.strip(), email
        self.save(a)
        return a

    def delete(self) -> None:
        """Remove the account from this computer. Hosted: also asks the server to delete it (an admin does that)."""
        if self.hosted:
            s = self.session()
            if s:
                try:
                    self.backend.request_deletion(s)
                except BackendError:
                    pass
            self.sign_out()
        self.db.save_settings({self.KEY: None})
