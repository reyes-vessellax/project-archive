"""The beta backend's SQL, run for real: a throwaway Postgres gets a stand-in for the Supabase pieces
(auth.users, auth.uid(), storage) and then the actual migration. Skipped where Postgres isn't installed."""
import os
import shutil
import subprocess
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = sorted((ROOT / "backend" / "supabase" / "migrations").glob("*.sql"))
STUB = ROOT / "backend" / "tests" / "stub_supabase.sql"


def _bin(name: str) -> str | None:
    found = shutil.which(name)
    if found:
        return found
    for d in sorted(Path("/usr/lib/postgresql").glob("*/bin"), reverse=True):
        if (d / name).exists():
            return str(d / name)
    return None


INITDB, PG_CTL, PSQL = _bin("initdb"), _bin("pg_ctl"), _bin("psql")
AS_USER = ["runuser", "-u", "postgres", "--"] if hasattr(os, "geteuid") and os.geteuid() == 0 and shutil.which("runuser") else []
pytestmark = pytest.mark.skipif(not (INITDB and PG_CTL and PSQL), reason="Postgres not installed")


@pytest.fixture(scope="module")
def pg(tmp_path_factory):
    base = Path("/tmp") / f"digmart-pg-{uuid.uuid4().hex[:8]}"          # short path: unix sockets have a length limit
    base.mkdir(mode=0o777); os.chmod(base, 0o777)
    data, port = base / "data", 54000 + os.getpid() % 900

    def run(*cmd, **kw):
        return subprocess.run([*AS_USER, *cmd], capture_output=True, text=True, **kw)
    r = run(INITDB, "-D", str(data), "-U", "postgres", "-A", "trust")
    if r.returncode:
        shutil.rmtree(base, ignore_errors=True); pytest.skip("couldn't start a test Postgres: " + r.stderr[-200:])
    r = run(PG_CTL, "-D", str(data), "-w", "-o", f"-p {port} -c listen_addresses='' -k {base}", "-l", str(base / "log"), "start")
    if r.returncode:
        shutil.rmtree(base, ignore_errors=True); pytest.skip("couldn't start a test Postgres: " + r.stderr[-200:])

    def sql(text: str, role: str = "", uid: str = "", ok: bool = True) -> str:
        """Run SQL as a Supabase role (and signed-in user). Returns the output; raises on error unless ok=False."""
        pre = ""
        if role:
            pre = f"set request.jwt.claim.sub = '{uid}'; set role {role};\n"
        r = run(PSQL, "-h", str(base), "-p", str(port), "-U", "postgres", "-X", "-q", "-A", "-t", "-v", "ON_ERROR_STOP=1",
                input=pre + text)
        if ok and r.returncode:
            raise AssertionError(r.stderr)
        return (r.stdout + ("\nERROR " + r.stderr if r.returncode else "")).strip()
    try:
        sql(STUB.read_text())
        for m in MIGRATIONS:
            sql(m.read_text())
        yield sql
    finally:
        run(PG_CTL, "-D", str(data), "-m", "immediate", "stop")
        shutil.rmtree(base, ignore_errors=True)


def signup(sql, email, code=None, name="T", ok=True):
    meta = "{" + f'"name": "{name}"' + (f', "invite_code": "{code}"' if code is not None else "") + "}"
    out = sql(f"insert into auth.users (email, raw_user_meta_data) values ('{email}', '{meta}') returning id;", ok=ok)
    return out.splitlines()[0] if ok else out


def test_the_migration_can_be_applied_twice(pg):
    for m in MIGRATIONS:
        pg(m.read_text())


def test_sign_up_needs_an_unused_invite_and_uses_it_up(pg):
    pg("insert into invite_codes (code, note) values ('DIGAAAA1111', 'first'), ('DIGBBBB2222', 'second');"
       "insert into invite_codes (code, expires_at) values ('DIGOLD000000', now() - interval '1 day');")
    assert "ERROR" in pg("insert into invite_codes (code) values ('dig-with-dashes');", ok=False)   # stored clean, always
    assert "invite_required" in signup(pg, "none@x.com", None, ok=False)
    assert "invite_invalid" in signup(pg, "wrong@x.com", "NOPE-NOPE", ok=False)
    assert "invite_invalid" in signup(pg, "late@x.com", "DIGOLD000000", ok=False)
    assert pg("select count(*) from auth.users;") == "0"                 # a refused sign-up leaves nothing behind
    # typed the way people type it: lower case, with dashes and spaces
    assert pg("select check_invite(' dig-aaaa-1111 ');", role="anon") == "t"
    a = signup(pg, "a@x.com", "dig aaaa-1111", name="Ana")
    assert pg("select check_invite('DIG-AAAA-1111');", role="anon") == "f"
    assert "invite_invalid" in signup(pg, "b@x.com", "DIG-AAAA-1111", ok=False)      # one time only
    assert pg(f"select used_email || '|' || (used_by = '{a}')::text from invite_codes where code = 'DIGAAAA1111';") == "a@x.com|true"
    assert pg(f"select name || '|' || plan || '|' || invite_code from profiles where id = '{a}';") == "Ana|beta|DIGAAAA1111"


def test_two_people_racing_for_one_code_only_one_gets_in(pg):
    import threading
    pg("insert into invite_codes (code) values ('RACE00000001');")
    out = []
    ts = [threading.Thread(target=lambda i=i: out.append(signup(pg, f"race{i}@x.com", "RACE00000001", ok=False))) for i in range(6)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert sum("invite_invalid" in o for o in out) == 5
    assert pg("select count(*) from auth.users where email like 'race%';") == "1"


def test_a_user_sees_and_changes_only_their_own_rows(pg):
    pg("insert into invite_codes (code) values ('ROWS00000001'), ('ROWS00000002');")
    a, b = signup(pg, "ra@x.com", "ROWS00000001"), signup(pg, "rb@x.com", "ROWS00000002")
    assert pg("select count(*) from profiles;", role="authenticated", uid=a) == "1"
    assert pg("select email from profiles;", role="authenticated", uid=a) == "ra@x.com"
    pg("update profiles set dj_name = 'DJ A', bio = 'hi';", role="authenticated", uid=a)       # touches only A's row
    assert pg(f"select dj_name from profiles where id = '{b}';") == ""
    for forbidden in ("update profiles set plan = 'pro';", "update profiles set disabled = false;",
                      "update profiles set email = 'x@y.z';", "delete from profiles;", "select * from invite_codes;",
                      "insert into invite_codes (code) values ('SELFMADE0001');", "select * from beta_users;",
                      "select * from reports;", "select * from auth.users;"):
        assert "ERROR" in pg(forbidden, role="authenticated", uid=a, ok=False), forbidden
    for forbidden in ("select * from profiles;", "select * from invite_codes;", "select check_in('devicedevice', 'mac', '1');",
                      "insert into reports (note) values ('x');"):
        assert "ERROR" in pg(forbidden, role="anon", ok=False), forbidden


def test_check_in_records_the_install_and_reports_a_disabled_account(pg):
    pg("insert into invite_codes (code) values ('DEVS00000001');")
    a = signup(pg, "dev@x.com", "DEVS00000001")
    assert '"disabled": false' in pg("select check_in('install-0001', 'macOS', '0.9.35');", role="authenticated", uid=a)
    pg("select check_in('install-0001', 'macOS', '0.9.36');", role="authenticated", uid=a)
    assert pg(f"select count(*) || '|' || max(app_version) from devices where user_id = '{a}';") == "1|0.9.36"
    pg(f"update profiles set disabled = true where id = '{a}';")
    assert '"disabled": true' in pg("select check_in('install-0001', 'macOS', '0.9.36');", role="authenticated", uid=a)
    assert pg(f"select devices || '|' || reports from beta_users where id = '{a}';") == "1|0"


def test_reports_are_filed_under_the_users_own_name_and_folder(pg):
    pg("insert into invite_codes (code) values ('REPS00000001'), ('REPS00000002');")
    a, b = signup(pg, "pa@x.com", "REPS00000001"), signup(pg, "pb@x.com", "REPS00000002")
    pg(f"insert into reports (kind, note, app_version, file_path) values ('crash', 'boom', '0.9.35', '{a}/r.zip');",
       role="authenticated", uid=a)
    assert pg("select user_id || '|' || kind || '|' || status from reports;") == f"{a}|crash|new"
    assert "ERROR" in pg(f"insert into reports (user_id, note) values ('{b}', 'as someone else');", role="authenticated", uid=a, ok=False)
    assert "ERROR" in pg("insert into reports (status, note) values ('fixed', 'x');", role="authenticated", uid=a, ok=False)
    pg(f"insert into storage.objects (bucket_id, name) values ('reports', '{a}/r.zip');", role="authenticated", uid=a)
    assert "ERROR" in pg(f"insert into storage.objects (bucket_id, name) values ('reports', '{b}/r.zip');", role="authenticated", uid=a, ok=False)
    assert pg("select public::text || '|' || file_size_limit from storage.buckets where id = 'reports';") == "false|20971520"
