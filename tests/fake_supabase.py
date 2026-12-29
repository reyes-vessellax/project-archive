"""A small stand-in for the Supabase project the beta backend runs on: the auth, REST and storage calls the
app and the admin tool make, with the same rules the real migration enforces (one-time invites, confirmed
email before sign-in, own rows only). The SQL itself is tested for real in test_backend_sql.py."""
import json
import re
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

ANON, SERVICE = "anon-key", "service-key"


def clean(code):
    return re.sub(r"[^A-Za-z0-9]", "", code or "").upper()


class FakeSupabase:
    def __init__(self):
        self.invites, self.users, self.profiles = {}, {}, {}        # code -> row, email -> row, uid -> row
        self.devices, self.reports, self.objects = {}, [], {}
        self.refresh, self.access = {}, {}                           # token -> uid
        self.emails = []                                             # (kind, address) "sent"
        self.down = False                                            # True: every call fails like a dead network
        self.calls = []
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, code, body=None, raw=None):
                data = raw if raw is not None else (json.dumps(body).encode() if body is not None else b"")
                self.send_response(code); self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)

            def _handle(self):
                n = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(n) if n else b""
                u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}
                fake.calls.append((self.command, u.path))
                if self.headers.get("apikey") not in (ANON, SERVICE):
                    return self._send(401, {"message": "Invalid API key"})
                bearer = (self.headers.get("Authorization") or "").removeprefix("Bearer ")
                who = "service" if bearer == SERVICE else fake.access.get(bearer)
                try:
                    body = json.loads(raw) if raw and "json" in (self.headers.get("Content-Type") or "") else {}
                except ValueError:
                    body = {}
                code, out = fake.route(self.command, u.path, q, body, raw, who)
                self._send(code, out if not isinstance(out, bytes) else None, out if isinstance(out, bytes) else None)
            do_GET = do_POST = do_PATCH = do_PUT = _handle

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown(); self.server.server_close()

    # what an admin or the outside world does ------------------------------------------------
    def add_invite(self, code, expired=False):
        self.invites[clean(code)] = {"code": clean(code), "note": "", "used_at": None, "used_email": None, "used_by": None,
                                     "expired": expired, "created_at": "2026-12-18T00:00:00Z"}

    def click_link(self, email):
        """The person clicks the link in the confirmation email."""
        self.users[email]["confirmed"] = True

    def _tokens(self, user):
        a, r = "at-" + uuid.uuid4().hex, "rt-" + uuid.uuid4().hex
        self.access[a] = user["id"]; self.refresh[r] = user["id"]
        return {"access_token": a, "refresh_token": r, "expires_in": 3600,
                "user": {"id": user["id"], "email": user["email"], "email_confirmed_at": "2026-12-18T00:00:00Z"}}

    def _invite_ok(self, code):
        i = self.invites.get(clean(code))
        return bool(i and not i["used_at"] and not i["expired"])

    # the API -----------------------------------------------------------------------------------
    def route(self, method, path, q, body, raw, who):
        if path == "/rest/v1/rpc/check_invite":
            return 200, self._invite_ok(body.get("code"))
        if path == "/auth/v1/signup":
            email = (body.get("email") or "").lower()
            if email in self.users and self.users[email]["confirmed"]:
                return 200, {"id": str(uuid.uuid4()), "email": email, "identities": []}     # pretends, creates nothing
            if email in self.users:
                self.emails.append(("confirm", email))
                return 200, {"id": self.users[email]["id"], "email": email, "identities": [{}]}
            code = (body.get("data") or {}).get("invite_code")
            if not self._invite_ok(code):
                return 500, {"code": "unexpected_failure", "msg": "Database error saving new user"}
            uid = str(uuid.uuid4())
            self.users[email] = {"id": uid, "email": email, "password": body.get("password"), "confirmed": False}
            self.invites[clean(code)].update(used_at="2026-12-18T01:00:00Z", used_email=email, used_by=uid)
            self.profiles[uid] = {"id": uid, "email": email, "name": (body.get("data") or {}).get("name", ""), "dj_name": "",
                                  "bio": "", "plan": "beta", "disabled": False, "invite_code": clean(code),
                                  "created_at": "2026-12-18T01:00:00Z", "delete_requested_at": None}
            self.emails.append(("confirm", email))
            return 200, {"id": uid, "email": email, "identities": [{}]}
        if path == "/auth/v1/token" and q.get("grant_type") == "password":
            u = self.users.get((body.get("email") or "").lower())
            if not u or u["password"] != body.get("password"):
                return 400, {"error_code": "invalid_credentials", "msg": "Invalid login credentials"}
            if not u["confirmed"]:
                return 400, {"error_code": "email_not_confirmed", "msg": "Email not confirmed"}
            return 200, self._tokens(u)
        if path == "/auth/v1/token" and q.get("grant_type") == "refresh_token":
            uid = self.refresh.pop(body.get("refresh_token"), None)                         # each one works once
            u = next((x for x in self.users.values() if x["id"] == uid), None)
            if not u:
                return 400, {"error_code": "refresh_token_not_found", "msg": "Invalid Refresh Token"}
            return 200, self._tokens(u)
        if path == "/auth/v1/resend":
            self.emails.append(("confirm", body.get("email"))); return 200, {}
        if path == "/auth/v1/recover":
            self.emails.append(("reset", body.get("email"))); return 200, {}
        if path == "/auth/v1/logout":
            return 204, None
        if who is None:
            return 401, {"message": "JWT expired"}
        user = next((x for x in self.users.values() if x["id"] == who), None)
        if path == "/auth/v1/user" and method == "PUT":
            if "password" in body:
                user["password"] = body["password"]
            if "email" in body:
                self.emails.append(("change", body["email"]))
            return 200, {"id": who}
        if path == "/rest/v1/rpc/check_in":
            self.devices[(who, body["device_id"])] = {"user_id": who, **body}
            p = self.profiles[who]
            return 200, {"plan": p["plan"], "disabled": p["disabled"]}
        if path == "/rest/v1/profiles":
            if who == "service":
                rows = [p for p in self.profiles.values() if "email" not in q or q["email"] == "eq." + p["email"]]
            else:
                rows = [self.profiles[who]] if q.get("id") in (None, "eq." + who) else []
            if method == "PATCH":
                allowed = None if who == "service" else {"name", "dj_name", "bio", "delete_requested_at"}
                if allowed is not None and set(body) - allowed:
                    return 403, {"message": "permission denied for table profiles"}
                for r in rows:
                    r.update(body)
            return 200, rows
        if path == "/rest/v1/reports":
            if method == "POST":
                if who == "service":
                    return 400, {}
                self.reports.append({"id": len(self.reports) + 1, "user_id": who, "status": "new",
                                     "created_at": "2026-12-18T02:00:00Z", **body})
                return 201, None
            if who != "service":
                return 403, {"message": "permission denied for table reports"}
            rows = [r for r in self.reports if ("id" not in q or q["id"] == f"eq.{r['id']}")
                    and ("status" not in q or q["status"] == "eq." + r["status"])]
            if method == "PATCH":
                for r in rows:
                    r.update(body)
            return 200, rows
        if path.startswith("/storage/v1/object/reports/"):
            name = unquote(path.split("/storage/v1/object/reports/", 1)[1])
            if method == "POST":
                if who == "service" or name.split("/")[0] != who:
                    return 403, {"message": "new row violates row-level security policy"}
                self.objects[name] = raw; return 200, {"Key": name}
            if who != "service" or name not in self.objects:
                return 404, {"message": "not found"}
            return 200, self.objects[name]
        if who != "service":
            return 403, {"message": "permission denied"}
        if path == "/rest/v1/invite_codes":
            if method == "POST":
                for r in body if isinstance(body, list) else [body]:
                    if r["code"] != clean(r["code"]):
                        return 400, {"message": "check constraint"}
                    self.invites[r["code"]] = {"used_at": None, "used_email": None, "used_by": None, "expired": False,
                                               "created_at": "2026-12-18T00:00:00Z", **r}
                return 201, None
            return 200, list(self.invites.values())
        if path == "/rest/v1/beta_users":
            return 200, [{**p, "email_confirmed_at": "x" if self.users[p["email"]]["confirmed"] else None, "last_seen": None,
                          "devices": sum(1 for d in self.devices if d[0] == p["id"]),
                          "reports": sum(1 for r in self.reports if r["user_id"] == p["id"])} for p in self.profiles.values()]
        if path == "/rest/v1/devices":
            return 200, list(self.devices.values())
        return 404, {"message": "no such route " + path}
