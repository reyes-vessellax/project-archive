"""Regression tests for the 2026-11-18 audit fixes (docs/audits/AUDIT_2026-11-18.md)."""
from __future__ import annotations

import hashlib
import io
import json
import os
import subprocess
import sys
import threading
import time
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.adapters.base import Candidate
from app.core import jobs as J
from app.core import net, procs


# -- "already have it": no newest-N window, no rebuild on progress ticks ------------------------------------------
def _job(svc, jid, name, state, user="u", path=None):
    svc.db.insert_job(id=jid, source_kind="soulseek", original_name=name, state=state,
                      remote_user=user, remote_path=path or f"@@x\\Music\\{name}")


def test_already_have_sees_old_library_tracks_behind_thousands_of_rejects(service):
    _job(service, "kept", "Kessler Avenue - Night Bus.mp3", J.PROMOTED)
    time.sleep(1.1)                                         # created_at is to the second: the keeper is the OLDEST row
    with service.db._lock, service.db._con:
        service.db._con.executemany(
            "INSERT INTO jobs (id, source_kind, original_name, state, created_at, updated_at) VALUES (?,?,?,?,?,?)",
            [(f"r{i}", "soulseek", f"Other {i}.mp3", J.REJECTED, "2099-01-01T00:00:00", "2099-01-01T00:00:00")
             for i in range(6000)])
    service.db._shape_writes += 1
    cand = Candidate(source_kind="soulseek", user="someone", remote_path="@@y\\Kessler Avenue - Night Bus.mp3",
                     display_name="Kessler Avenue - Night Bus.mp3", size=1, extension="mp3")
    hit = service.already_have(cand)
    assert hit and hit["where"] == "library" and hit["job_id"] == "kept"


def test_download_progress_does_not_rebuild_the_have_index(service):
    _job(service, "q1", "A - B.mp3", J.QUEUED)
    service.have_index()
    built = service._have
    for pct in (10.0, 20.0, 30.0):
        service.db.update_job("q1", progress=pct, message="InProgress")
    assert service.have_index() is built[1]                 # same object: not rebuilt
    service.db.update_job("q1", state=J.STAGING)
    assert service.have_index() is not built[1]             # a real change rebuilds


# -- preview vs. a real download of the same file name -------------------------------------------------------------
def test_preview_refuses_a_name_that_is_downloading(service):
    from app.core.service import ActionBlocked
    service._adapter_or_block = lambda: SimpleNamespace()
    service.settings.extensions = ["mp3"]
    _job(service, "dl", "Track.mp3", J.QUEUED, path="@@peer\\Music\\Track.mp3")
    cand = Candidate(source_kind="soulseek", user="other", remote_path="@@other\\Stuff\\Track.mp3",
                     display_name="Track.mp3", size=8_000_000, extension="mp3", free_slot=True, queue_length=0,
                     bitrate_kbps=320, length_s=200)
    with pytest.raises(ActionBlocked, match="downloading right now"):
        service._snippet_preview(cand)


def test_a_download_makes_a_same_named_preview_step_aside(service):
    service._pv_name = "Track.mp3"                           # a preview of that name is running
    released = []

    def preview_notices():
        while not service._pv_yield:
            time.sleep(0.01)
        released.append(True)
        with service._names_lock:
            service._pv_name = None                          # what the preview's cleanup does
    t = threading.Thread(target=preview_notices); t.start()
    service._make_way_for_download("Track.mp3")
    t.join(2)
    assert released and service._pv_name is None
    assert "Track.mp3" in service._dl_pending               # no new preview of it until the job is in the DB
    service._download_requested("Track.mp3")
    assert "Track.mp3" not in service._dl_pending


# -- engine start never kills someone else's process ---------------------------------------------------------------
@pytest.mark.skipif(sys.platform == "win32", reason="uses a POSIX sleep binary")
def test_only_our_engines_are_ours(tmp_path):
    p = subprocess.Popen(["sleep", "30"])
    try:
        exe = procs.exe_path(p.pid)
        assert exe is not None and exe.name == "sleep"
        # a generic name ("slskd") counts only inside our own engine folder
        assert not procs.is_our_engine(p.pid, ("sleep",), None, generic=("sleep",))
        assert not procs.is_our_engine(p.pid, ("sleep",), tmp_path, generic=("sleep",))
        assert procs.is_our_engine(p.pid, ("sleep",), exe.parent, generic=("sleep",))
        # a branded name is ours wherever it runs; a different name never is
        assert procs.is_our_engine(p.pid, ("sleep",), None, generic=())
        assert not procs.is_our_engine(p.pid, ("DigMart Engine",), exe.parent)
    finally:
        p.kill(); p.wait()


def test_a_stale_pid_file_never_kills_a_stranger(tmp_path, monkeypatch):
    from app.config import Settings
    from app.core.credentials import CredentialStore
    from app.core.slskd_manager import SlskdManager
    m = SlskdManager(Settings(), creds=CredentialStore(tmp_path / "s.json", use_keyring=False),
                     instance_dir=tmp_path / "client", binary_dir=tmp_path / "engine")
    m.instance_dir.mkdir()
    (m.instance_dir / "engine.pid").write_text("4242")
    killed = []
    monkeypatch.setattr(procs, "kill_pid", lambda pid, grace_s=3.0: killed.append(pid))
    monkeypatch.setattr(procs, "is_our_engine", lambda pid, names, home, generic=("slskd",): False)
    monkeypatch.setattr(procs, "_pids_named", lambda names: [4242, 777])
    monkeypatch.setattr("time.sleep", lambda s: None)
    m._end_strays()
    assert killed == []


def test_unknown_process_is_never_ours():
    assert procs.is_our_engine(2 ** 30, ("slskd",), Path("/")) is False


# -- one polite spacing per host for the whole app -----------------------------------------------------------------
def test_pace_spaces_one_host_and_leaves_others_alone(monkeypatch):
    monkeypatch.setattr(net, "_next_at", {})
    t = [100.0]
    slept = []
    clock = lambda: t[0]
    sleep = lambda s: slept.append(round(s, 2))
    assert net.pace("musicbrainz.org", clock=clock, sleep=sleep) == 0
    assert net.pace("musicbrainz.org", clock=clock, sleep=sleep) == pytest.approx(1.1)
    assert net.pace("musicbrainz.org", clock=clock, sleep=sleep) == pytest.approx(2.2)   # slots queue up
    assert net.pace("api.deezer.com", clock=clock, sleep=sleep) == 0                     # unlisted: never waits
    assert net._host(SimpleNamespace(full_url="https://MusicBrainz.org/ws/2/x")) == "musicbrainz.org"


# -- vendored binaries: pinned and checked --------------------------------------------------------------------------
def _zip(files: dict[str, bytes]) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n, data in files.items():
            z.writestr(n, data)
    return b.getvalue()


def _fake_lock(tmp_path, monkeypatch, blobs: dict[str, bytes], tamper: str = ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packaging"))
    import fetch_vendor as F
    from app.config import ENGINE_VERSION
    sha = lambda b: hashlib.sha256(b).hexdigest()
    lock = {"ffmpeg_version": "9", "slskd_version": ENGINE_VERSION, "platforms": {"macos-arm64": {
        "ffmpeg": [{"url": "https://h/ffmpeg.zip", "sha256": sha(blobs["ffmpeg.zip"]), "take": {"ffmpeg": "ffmpeg"}},
                   {"url": "https://h/COPYING", "sha256": sha(blobs["COPYING"]), "save_as": "FFMPEG-LICENSE.txt"}],
        "slskd": {"url": "https://h/slskd.zip", "sha256": sha(blobs["slskd.zip"]), "binary": "slskd"}}}}
    lp = tmp_path / "vendor.lock.json"; lp.write_text(json.dumps(lock))
    monkeypatch.setattr(F, "LOCK", lp)
    served = dict(blobs)
    if tamper:
        served[tamper] = served[tamper] + b"!"

    class Resp(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): return False
    opener = lambda req, timeout=0: Resp(served[req.full_url.rsplit("/", 1)[-1]])
    root = tmp_path / "repo"; root.mkdir()
    return F, root, opener


def test_fetch_vendor_lays_out_checked_files(tmp_path, monkeypatch):
    blobs = {"ffmpeg.zip": _zip({"bin/ffmpeg": b"FF"}), "COPYING": b"GPL",
             "slskd.zip": _zip({"slskd": b"ENGINE", "LICENSE": b"AGPL"})}
    F, root, opener = _fake_lock(tmp_path, monkeypatch, blobs)
    F.fetch("macos-arm64", root=root, opener=opener)
    from app.config import APP_NAME
    assert (root / "vendor/ffmpeg/ffmpeg").read_bytes() == b"FF"
    assert (root / "vendor/ffmpeg/FFMPEG-LICENSE.txt").read_bytes() == b"GPL"
    assert (root / "vendor/slskd" / f"{APP_NAME} Engine").read_bytes() == b"ENGINE"
    assert (root / "vendor/slskd/LICENSE").exists()


def test_fetch_vendor_refuses_a_tampered_download(tmp_path, monkeypatch):
    blobs = {"ffmpeg.zip": _zip({"ffmpeg": b"FF"}), "COPYING": b"GPL", "slskd.zip": _zip({"slskd": b"E"})}
    F, root, opener = _fake_lock(tmp_path, monkeypatch, blobs, tamper="slskd.zip")
    with pytest.raises(F.Mismatch, match="sha256"):
        F.fetch("macos-arm64", root=root, opener=opener)
    assert not (root / "vendor/slskd/slskd").exists()


def test_vendor_lock_pins_the_engine_version_the_app_names():
    from app.config import ENGINE_VERSION
    lock = json.loads((Path(__file__).resolve().parents[1] / "packaging/vendor.lock.json").read_text())
    assert lock["slskd_version"] == ENGINE_VERSION
    for plat in lock["platforms"].values():
        for item in [*plat["ffmpeg"], plat["slskd"]]:
            assert item["url"].startswith("https://") and len(item["sha256"]) == 64
            assert "latest" not in item["url"]                  # never a moving target
