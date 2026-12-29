"""Admin for the beta backend: invite codes, users, reports and backups. For the two of us only.

    python -m tools.beta.admin invite 10 --note "Houston DJs" --days 30     make ten one-time codes
    python -m tools.beta.admin invites                                      every code and who used it
    python -m tools.beta.admin users                                        who is in the beta, last seen, reports
    python -m tools.beta.admin disable someone@example.com                  switch an account off (enable undoes it)
    python -m tools.beta.admin reports                                      new bug and crash reports
    python -m tools.beta.admin fetch 12                                     download report 12's zip, mark it seen
    python -m tools.beta.admin backup                                       save every table to one dated JSON file
    python -m tools.beta.admin ping                                         touch the project (keeps a free one awake)

It needs two environment variables, and never anything checked into the repository:
    DIGMART_BACKEND_URL   the project address, https://<project>.supabase.co
    DIGMART_ADMIN_KEY     the project's SECRET (service_role) key. It bypasses every rule: keep it out of the
                          app, out of git, out of chat. Rotate it in the Supabase dashboard if it ever leaks.
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"       # no 0/O or 1/I: codes get read out and typed by hand
TABLES = ("invite_codes", "profiles", "devices", "reports")


def new_code() -> str:
    """12 random characters (about 60 bits). Stored without dashes; shown as DIG-XXXX-XXXX-XXXX."""
    return "DIG" + "".join(secrets.choice(ALPHABET) for _ in range(12))


def pretty(code: str) -> str:
    body = code[3:] if code.startswith("DIG") else code
    return "DIG-" + "-".join(body[i:i + 4] for i in range(0, len(body), 4))


class Admin:
    def __init__(self, url: str, key: str, opener=None):
        if not url or not key:
            raise SystemExit("Set DIGMART_BACKEND_URL and DIGMART_ADMIN_KEY first (see docs/BETA_BACKEND.md).")
        self.url, self.key = url.rstrip("/"), key
        self._open = opener or self._default_open

    @staticmethod
    def _default_open(req, timeout=30):
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from app.core import net
        return net.urlopen(req, timeout=timeout)

    def call(self, method: str, path: str, body=None, headers: dict | None = None, raw: bool = False):
        h = {"apikey": self.key, "Authorization": f"Bearer {self.key}", "Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode(); h["Content-Type"] = "application/json"
        h.update(headers or {})
        req = urllib.request.Request(self.url + path, data=data, method=method, headers=h)
        try:
            with self._open(req, timeout=30) as r:
                blob = r.read()
        except urllib.error.HTTPError as e:
            raise SystemExit(f"The server said no ({e.code}): {e.read().decode('utf-8', 'replace')[:300]}")
        except (urllib.error.URLError, OSError) as e:
            raise SystemExit(f"Couldn't reach the server: {e}")
        if raw:
            return blob
        return json.loads(blob) if blob.strip() else None

    # ------------------------------------------------------------------ invites
    def make_invites(self, count: int, note: str = "", days: int | None = None) -> list[str]:
        expires = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + days * 86400)) if days else None
        rows = [{"code": new_code(), "note": note, "expires_at": expires} for _ in range(count)]
        self.call("POST", "/rest/v1/invite_codes", rows, {"Prefer": "return=minimal"})
        return [r["code"] for r in rows]

    def invites(self) -> list[dict]:
        return self.call("GET", "/rest/v1/invite_codes?select=*&order=created_at.desc") or []

    # ------------------------------------------------------------------ users
    def users(self) -> list[dict]:
        return self.call("GET", "/rest/v1/beta_users?select=*&order=created_at.desc") or []

    def set_disabled(self, email: str, off: bool) -> int:
        rows = self.call("PATCH", "/rest/v1/profiles?email=eq." + urllib.parse.quote(email.strip().lower()),
                         {"disabled": off}, {"Prefer": "return=representation"}) or []
        return len(rows)

    # ------------------------------------------------------------------ reports
    def reports(self, only_new: bool = True) -> list[dict]:
        q = "/rest/v1/reports?select=*&order=created_at.desc" + ("&status=eq.new" if only_new else "")
        return self.call("GET", q) or []

    def fetch_report(self, report_id: int, out_dir: Path) -> Path:
        rows = self.call("GET", f"/rest/v1/reports?select=*&id=eq.{int(report_id)}") or []
        if not rows:
            raise SystemExit(f"No report {report_id}.")
        r = rows[0]
        out_dir.mkdir(parents=True, exist_ok=True)
        dest = out_dir / f"report-{r['id']}-{r['kind']}.zip"
        if r.get("file_path"):
            dest.write_bytes(self.call("GET", "/storage/v1/object/reports/" + urllib.parse.quote(r["file_path"]), raw=True))
        (out_dir / f"report-{r['id']}.json").write_text(json.dumps(r, indent=1), "utf-8")
        self.call("PATCH", f"/rest/v1/reports?id=eq.{int(report_id)}", {"status": "seen"}, {"Prefer": "return=minimal"})
        return dest

    # ------------------------------------------------------------------ backup
    def backup(self, out_dir: Path) -> Path:
        """Every table of ours as JSON, 1,000 rows a page. Sign-in data (password hashes) lives in Supabase's own
        auth tables and is not in this file: for a full copy use `pg_dump` with the database password
        (docs/BETA_BACKEND.md, "Backups")."""
        out = {"made_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "tables": {}}
        for t in TABLES:
            rows, start = [], 0
            while True:
                page = self.call("GET", f"/rest/v1/{t}?select=*", headers={"Range-Unit": "items", "Range": f"{start}-{start + 999}"}) or []
                rows += page
                if len(page) < 1000:
                    break
                start += 1000
            out["tables"][t] = rows
        out_dir.mkdir(parents=True, exist_ok=True)
        dest = out_dir / f"digmart-beta-{time.strftime('%Y%m%d-%H%M%S', time.gmtime())}.json"
        dest.write_text(json.dumps(out, indent=1), "utf-8")
        return dest


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tools.beta.admin", description="DigMart beta admin")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("invite"); p.add_argument("count", type=int); p.add_argument("--note", default="")
    p.add_argument("--days", type=int, default=None, help="codes stop working after this many days (default: never)")
    sub.add_parser("invites"); sub.add_parser("users"); sub.add_parser("ping")
    for name in ("disable", "enable"):
        sub.add_parser(name).add_argument("email")
    p = sub.add_parser("reports"); p.add_argument("--all", action="store_true")
    p = sub.add_parser("fetch"); p.add_argument("id", type=int); p.add_argument("--out", default="beta-reports")
    p = sub.add_parser("backup"); p.add_argument("--out", default="beta-backups")
    a = ap.parse_args(argv)
    adm = Admin(os.environ.get("DIGMART_BACKEND_URL", ""), os.environ.get("DIGMART_ADMIN_KEY", ""))
    if a.cmd == "invite":
        if not 1 <= a.count <= 500:
            raise SystemExit("Make between 1 and 500 codes at a time.")
        for c in adm.make_invites(a.count, a.note, a.days):
            print(pretty(c))
    elif a.cmd == "invites":
        for r in adm.invites():
            state = f"used by {r['used_email']} on {(r['used_at'] or '')[:10]}" if r.get("used_at") else "unused"
            print(f"{pretty(r['code'])}  {state:<46} {r.get('note') or ''}")
    elif a.cmd == "users":
        for r in adm.users():
            flags = ("OFF " if r.get("disabled") else "") + ("" if r.get("email_confirmed_at") else "unconfirmed ")
            print(f"{r['email']:<34} {r.get('name') or '':<20} joined {(r['created_at'] or '')[:10]}  last seen "
                  f"{(r.get('last_seen') or 'never')[:10]}  devices {r.get('devices', 0)}  reports {r.get('reports', 0)}  {flags}")
    elif a.cmd in ("disable", "enable"):
        n = adm.set_disabled(a.email, a.cmd == "disable")
        print(f"{a.cmd}d {a.email}" if n else f"No account with the email {a.email}.")
    elif a.cmd == "reports":
        for r in adm.reports(only_new=not a.all):
            print(f"#{r['id']:<5} {r['kind']:<6} {(r['created_at'] or '')[:16]}  {r.get('app_version') or '':<12} "
                  f"{r.get('platform') or '':<7} {(r.get('note') or '').splitlines()[0][:70] if r.get('note') else ''}")
    elif a.cmd == "fetch":
        print(adm.fetch_report(a.id, Path(a.out)))
    elif a.cmd == "backup":
        print(adm.backup(Path(a.out)))
    elif a.cmd == "ping":
        adm.call("GET", "/rest/v1/invite_codes?select=code&limit=1")
        print("ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
