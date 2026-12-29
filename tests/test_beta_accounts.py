"""Hosted (beta) accounts end to end against a stand-in server: invite-only sign-up, confirmed email, sign-in,
offline use, profile, password, check-in, reports and the admin tool. A build with no backend address must behave
exactly as before."""
import os
import zipfile

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.fake_supabase import ANON, SERVICE, FakeSupabase

PW = "correct-horse-battery"


@pytest.fixture
def server():
    s = FakeSupabase()
    yield s
    s.close()


@pytest.fixture
def hosted(service, server, tmp_path):
    """The service, pointed at the stand-in server the way a beta build is."""
    from app.core.account import AccountStore
    from app.core.backend import Backend
    from app.core.credentials import CredentialStore
    creds = CredentialStore(tmp_path / "beta-secrets.json", use_keyring=False)
    service.accounts = AccountStore(service.db, Backend(server.url, ANON), creds)
    return service


def join(hosted, server, email="dj@example.com", code="DIG-ABCD-EFGH-JKLM", name="Dee Jay"):
    server.add_invite(code)
    hosted.accounts.sign_up(name, email, PW, code)
    server.click_link(email)
    return hosted.accounts.sign_in(email, PW)


def test_a_build_without_a_backend_keeps_the_local_account(service):
    from app.core.account import AccountError
    acc = service.accounts
    assert not acc.hosted and acc.must_sign_in()
    acc.sign_up("T", "t@example.com", PW)                        # no invite, no email, no server
    assert not acc.must_sign_in() and not acc.pending and acc.session() is None
    assert acc.sign_in("t@example.com", PW).email == "t@example.com"
    assert acc.check_in("1.0") == {} and acc.send_report("nope.zip", "report", "", "1.0") is False
    with pytest.raises(AccountError):
        acc.send_password_reset("t@example.com")


def test_sign_up_needs_an_invite_then_a_confirmed_email(hosted, server):
    from app.core.account import AccountError
    acc = hosted.accounts
    assert acc.hosted and acc.must_sign_in()
    with pytest.raises(AccountError, match="invite"):
        acc.sign_up("Dee", "dj@example.com", PW, "")
    with pytest.raises(AccountError, match="isn't valid"):
        acc.sign_up("Dee", "dj@example.com", PW, "DIG-NOPE-NOPE-NOPE")
    assert acc.load() is None and not server.users              # nothing kept from a refused sign-up
    server.add_invite("DIGABCDEFGHJKLM")
    a = acc.sign_up("Dee", "DJ@Example.com", PW, " dig-abcd-efgh-jklm ")        # typed the way people type
    assert a.extra["pending"] and acc.pending and acc.must_sign_in()
    assert server.emails == [("confirm", "dj@example.com")]
    with pytest.raises(AccountError, match="confirm your email"):
        acc.sign_in("dj@example.com", PW)
    acc.resend_confirmation()
    assert server.emails[-1] == ("confirm", "dj@example.com")
    server.click_link("dj@example.com")
    a = acc.sign_in("dj@example.com", PW)
    assert not acc.pending and not acc.must_sign_in()
    assert a.name == "Dee" and a.extra["plan"] == "beta" and a.extra["uid"] == server.users["dj@example.com"]["id"]
    assert PW not in str(hosted.db.load_settings())              # the password itself is never stored
    # the code is spent
    with pytest.raises(AccountError, match="isn't valid"):
        acc.sign_up("Other", "other@example.com", PW, "DIG-ABCD-EFGH-JKLM")
    # and an email that already has an account is told so, even with a fresh code (which stays unused)
    server.add_invite("DIGSECONDCODE22")
    with pytest.raises(AccountError, match="already an account"):
        acc.sign_up("Dee", "dj@example.com", PW, "DIGSECONDCODE22")
    assert server.invites["DIGSECONDCODE22"]["used_at"] is None


def test_wrong_password_and_reset(hosted, server):
    from app.core.account import AccountError
    join(hosted, server)
    with pytest.raises(AccountError, match="doesn't match"):
        hosted.accounts.sign_in("dj@example.com", "wrong-password-here")
    hosted.accounts.send_password_reset("dj@example.com")
    assert server.emails[-1] == ("reset", "dj@example.com")
    with pytest.raises(AccountError):
        hosted.accounts.send_password_reset("not an email")


def test_the_app_still_opens_offline_from_the_cached_account(hosted, server):
    from app.core.account import AccountError
    from app.core.backend import Backend
    join(hosted, server)
    acc = hosted.accounts
    acc._session = None
    acc.backend = Backend("http://127.0.0.1:9", ANON)            # nothing listens there: the network is gone
    assert not acc.must_sign_in()                                # start-up doesn't need the server
    assert acc.sign_in("dj@example.com", PW).email == "dj@example.com"
    with pytest.raises(AccountError, match="reach"):
        acc.sign_in("dj@example.com", "wrong-password-here")
    assert acc.session() is None and acc.check_in("1.0") == {}
    with pytest.raises(AccountError, match="online"):
        acc.update_profile("Dee", "DJ Dee", "", "dj@example.com")
    # someone who never signed in on this machine can't get in offline
    hosted.db.save_settings({"account": None})
    with pytest.raises(AccountError, match="reach"):
        acc.sign_in("dj@example.com", PW)


def test_the_session_renews_itself_and_a_dead_one_asks_for_sign_in(hosted, server):
    join(hosted, server)
    acc = hosted.accounts
    first = acc.creds.get(acc.TOKEN)
    acc._session = None                                           # as after a restart
    assert acc.session().access_token and acc.creds.get(acc.TOKEN) != first      # renewed, new token kept
    acc._session = None
    server.refresh.clear()                                        # the server ended the session
    assert acc.session() is None and acc.must_sign_in()


def test_profile_password_and_email_changes_go_to_the_server(hosted, server):
    from app.core.account import AccountError
    join(hosted, server)
    acc = hosted.accounts
    uid = acc.load().extra["uid"]
    a = acc.update_profile("Dee Jay", "DJ Dee", "House and techno.", "dj@example.com")
    assert server.profiles[uid]["dj_name"] == "DJ Dee" and a.dj_name == "DJ Dee"
    a = acc.update_profile("Dee Jay", "DJ Dee", "", "new@example.com")
    assert a.email == "dj@example.com" and a.extra["new_email"] == "new@example.com"       # changes when the new link is clicked
    assert server.emails[-1] == ("change", "new@example.com")
    with pytest.raises(AccountError):
        acc.change_password("not-my-password", "another-long-password")
    acc.change_password(PW, "another-long-password")
    assert server.users["dj@example.com"]["password"] == "another-long-password"
    acc.sign_out()
    assert acc.must_sign_in()
    assert acc.sign_in("dj@example.com", "another-long-password").dj_name == "DJ Dee"      # profile comes back from the server


def test_check_in_records_the_install_and_a_switched_off_account_is_signed_out(hosted, server):
    join(hosted, server)
    acc = hosted.accounts
    uid = acc.load().extra["uid"]
    assert acc.check_in("0.9.35") == {"plan": "beta", "disabled": False}
    (key, row), = server.devices.items()
    assert key[0] == uid and row["app_version"] == "0.9.35" and len(row["device_id"]) == 32
    assert acc.device_id() == row["device_id"]                    # the same install id every time
    server.profiles[uid]["disabled"] = True
    assert hosted.beta_start()["disabled"] is True
    assert acc.must_sign_in()
    from app.core.account import AccountError
    with pytest.raises(AccountError, match="switched off"):
        acc.sign_in("dj@example.com", PW)


def test_reports_and_crashes_reach_the_server(hosted, server, monkeypatch):
    from app.config import data_dir
    join(hosted, server)
    uid = hosted.accounts.load().extra["uid"]
    path, sent = hosted.send_report("Search froze after three tries.")
    assert sent and path.exists()
    (name, blob), = server.objects.items()
    assert name.startswith(uid + "/") and zipfile.is_zipfile(path) and blob == path.read_bytes()
    assert server.reports[0]["kind"] == "report" and server.reports[0]["note"].startswith("Search froze")
    # a crash on the last run is sent on the next start, once
    (data_dir() / "crash.pending").write_text("Traceback (most recent call last):\n  boom\nValueError: x", "utf-8")
    hosted.beta_start()
    assert server.reports[-1]["kind"] == "crash" and "ValueError" in server.reports[-1]["note"]
    assert not (data_dir() / "crash.pending").exists()
    hosted.beta_start()
    assert len(server.reports) == 2
    # the user can turn that off
    s = hosted.settings; s.send_crash_reports = False; hosted.save_settings(s)
    (data_dir() / "crash.pending").write_text("boom", "utf-8")
    hosted.beta_start()
    assert len(server.reports) == 2 and not (data_dir() / "crash.pending").exists()


def test_a_user_cannot_reach_what_is_not_theirs(hosted, server):
    """The app's key and a user's session get nowhere near invites, other users or the admin views."""
    from app.core.backend import Backend, BackendError
    join(hosted, server)
    s = hosted.accounts.session()
    b = Backend(server.url, ANON)
    for path in ("/rest/v1/invite_codes?select=*", "/rest/v1/beta_users?select=*", "/rest/v1/reports?select=*"):
        with pytest.raises(BackendError):
            b._call("GET", path, token=s.access_token)
    with pytest.raises(BackendError):
        b._call("PATCH", "/rest/v1/profiles?id=eq." + s.user_id, {"plan": "pro"}, token=s.access_token)
    assert server.profiles[s.user_id]["plan"] == "beta"
    assert not Backend("", "").configured and not Backend("ftp://x", "k").configured and not Backend(server.url, "").configured


def test_admin_tool(hosted, server, tmp_path, capsys):
    import urllib.request
    from tools.beta.admin import Admin, new_code, pretty
    adm = Admin(server.url, SERVICE, opener=lambda req, timeout=30: urllib.request.urlopen(req, timeout=timeout))
    codes = adm.make_invites(3, note="Houston")
    assert len(set(codes)) == 3 and all(len(c) == 15 and c.isalnum() and c.isupper() for c in codes)
    assert pretty("DIGABCDEFGHJKLM") == "DIG-ABCD-EFGH-JKLM" and new_code() != new_code()
    hosted.accounts.sign_up("Dee", "dj@example.com", PW, pretty(codes[0]))       # the dashed form works at sign-up
    server.click_link("dj@example.com"); hosted.accounts.sign_in("dj@example.com", PW)
    used = [i for i in adm.invites() if i["used_at"]]
    assert [i["used_email"] for i in used] == ["dj@example.com"]
    hosted.accounts.check_in("0.9.35"); hosted.send_report("it broke")
    u, = adm.users()
    assert u["email"] == "dj@example.com" and u["devices"] == 1 and u["reports"] == 1
    r, = adm.reports()
    dest = adm.fetch_report(r["id"], tmp_path / "got")
    assert zipfile.is_zipfile(dest) and adm.reports() == [] and len(adm.reports(only_new=False)) == 1
    assert adm.set_disabled("dj@example.com", True) == 1 and adm.set_disabled("nobody@example.com", True) == 0
    assert hosted.accounts.check_in("0.9.35")["disabled"] is True
    import json
    saved = json.loads(adm.backup(tmp_path / "bk").read_text())
    assert set(saved["tables"]) == {"invite_codes", "profiles", "devices", "reports"} and len(saved["tables"]["invite_codes"]) == 3
    with pytest.raises(SystemExit):
        Admin("", "")


def test_first_run_screens_on_a_beta_build(hosted, server):
    from PySide6.QtWidgets import QApplication
    from app.ui.onboarding import Onboarding
    app = QApplication.instance() or QApplication([])
    server.add_invite("DIGABCDEFGHJKLM")
    ob = Onboarding(hosted); ob.resize(900, 800); ob.show(); app.processEvents()
    assert ob.currentWidget() is ob.signup and ob.signup.invite is not None
    su = ob.signup
    su.name.setText("Dee"); su.email.setText("dj@example.com"); su.pw.setText(PW); su._submit()
    assert "invite" in su.error.text().lower() and ob.currentWidget() is su
    su.invite.setText("dig-abcd-efgh-jklm"); su._submit()
    assert ob.currentWidget() is ob.confirm and "dj@example.com" in ob.confirm.text.text()
    ob.confirm._continue()                                         # too early: the link wasn't clicked yet
    assert "confirm your email" in ob.confirm.error.text() and ob.currentWidget() is ob.confirm
    ob.confirm._resend()
    assert server.emails.count(("confirm", "dj@example.com")) == 2
    server.click_link("dj@example.com")
    ob.confirm._continue(); app.processEvents()
    assert ob.currentWidget() is ob.library and not hosted.accounts.must_sign_in()
    # next start after signing out: the sign-in page, email filled in, with a way to reset the password
    hosted.accounts.sign_out()
    ob2 = Onboarding(hosted); ob2.show(); app.processEvents()
    assert ob2.currentWidget() is ob2.signin and ob2.signin.email.text() == "dj@example.com"
    ob2.signin._forgot()
    assert server.emails[-1] == ("reset", "dj@example.com")
    ob2.signin.pw.setText(PW); ob2.signin._submit()
    assert not hosted.accounts.must_sign_in()
    for w in (ob, ob2):
        w.close(); w.deleteLater()
    app.processEvents()


def test_an_account_from_before_the_beta_registers_once_and_keeps_its_profile(service, server, tmp_path):
    from PySide6.QtWidgets import QApplication
    from app.core.account import AccountStore
    from app.core.backend import Backend
    from app.core.credentials import CredentialStore
    from app.ui.onboarding import Onboarding
    app = QApplication.instance() or QApplication([])
    service.accounts.sign_up("Old Timer", "old@example.com", PW)
    service.accounts.update_profile("Old Timer", "DJ Old", "Since 0.3.", "old@example.com")
    service.accounts = AccountStore(service.db, Backend(server.url, ANON), CredentialStore(tmp_path / "s.json", use_keyring=False))
    assert service.accounts.must_sign_in()
    ob = Onboarding(service); ob.show(); app.processEvents()
    assert ob.currentWidget() is ob.signup and ob.signup.email.text() == "old@example.com" and ob.signup.name.text() == "Old Timer"
    server.add_invite("DIGOLDTIMER0001")
    ob.signup.invite.setText("DIGOLDTIMER0001"); ob.signup.pw.setText(PW); ob.signup._submit()
    server.click_link("old@example.com"); ob.confirm._continue()
    a = service.accounts.load()
    assert a.dj_name == "DJ Old" and a.bio == "Since 0.3." and a.extra["uid"]
    ob.close(); ob.deleteLater(); app.processEvents()
