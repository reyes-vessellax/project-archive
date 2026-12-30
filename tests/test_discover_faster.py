"""0.9.40: Discover doesn't make you wait, downloads fall back on other copies, and library rows reopen."""
import os
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from app.adapters.base import Candidate, SourceRefused
from app.core import jobs as J
from app.core import service as S
from app.core.service import ActionBlocked
from tests.test_soulseek import connected, search_all, slskd  # noqa: F401 - fixtures


def _cand(user, name="Los Cabra - Mekong.flac", **kw):
    return Candidate("soulseek", user, f"music\\{name}", 5_000_000, display_name=name, extension="flac", free_slot=True, **kw)


def _track(i, users):
    from app.core.crates import CrateTrack
    alts = [_cand(u, f"Artist {i} - Track {i}.flac") for u in users]
    return CrateTrack(f"Artist {i}", f"Track {i}", "", alts[0], alts)


@pytest.fixture
def page(service):
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QApplication
    from app.ui.discover_page import CrateRow, DiscoverPage
    app = QApplication.instance() or QApplication([])
    d = DiscoverPage(service); d.resize(1300, 900); d.show(); app.processEvents()
    d.app = app

    def add(name, tracks):
        row = CrateRow(name); row.tapped.connect(d._tap_tile); d.rows_box.addWidget(row)
        d.rows[name] = row; d._row_kind[name] = "STYLE"; d._row_tracks[name] = tracks; row.fill(tracks)
        return row
    d.rows = {}; d._row_kind = {}; d._row_tracks = {}; d._era_of = {}; d._tiles_by_img = {}
    d.add_row = add
    d._covers_for = lambda *a: None
    yield d
    d.shutdown(); d._spin_patience.stop()
    d.deleteLater(); app.sendPostedEvents(None, QEvent.DeferredDelete)


def _until(app, ok, s=5.0):
    end = time.monotonic() + s
    while time.monotonic() < end and not ok():
        app.processEvents(); time.sleep(0.01)
    return ok()


# ------------------------------------------------------------------------------------------ downloads
def test_a_source_that_refuses_hands_over_to_the_next_copy(connected):
    good = next(c for c in search_all(connected, "real track").candidates)
    job = connected.request_download(_cand("offline_guy"), alts=[_cand("offline_guy"), _cand("also_gone"), good])
    assert job["state"] == J.QUEUED and job["remote_user"] == good.user and job["transfer_id"]
    assert connected.dead_sources == {"offline_guy", "also_gone"}
    ready = []
    for _ in range(10):
        ready += connected.poll_downloads()
        if ready:
            break
    assert ready and ready[0]["id"] == job["id"]


def test_nobody_answering_leaves_the_queue_and_says_so(connected):
    with pytest.raises(ActionBlocked, match="taken off your queue"):
        connected.request_download(_cand("offline_guy"), alts=[_cand("also_gone")])
    assert connected.jobs() == []                                   # nothing with a Retry button left behind
    assert connected.db.jobs(include_hidden=True)[0]["state"] == J.ERROR


def test_a_download_that_fails_midway_moves_on_then_gives_up_once(connected, slskd):
    good = next(c for c in search_all(connected, "real track").candidates)
    slskd.fail_next_download = True
    connected.request_download(good, alts=[_cand("also_gone")])
    connected.poll_downloads()
    assert connected.jobs() == []
    said = connected.take_given_up()
    assert len(said) == 1 and "nobody sharing it" in said[0] and connected.take_given_up() == []


def test_when_our_own_connection_is_down_the_track_stays(connected, slskd):
    slskd.logged_in = False
    with pytest.raises(ActionBlocked):
        connected.request_download(_cand("offline_guy"), alts=[_cand("also_gone")])
    assert len(connected.jobs()) == 1 and not connected.dead_sources


def test_stuck_in_line_asks_someone_else(connected, slskd, monkeypatch):
    good = next(c for c in search_all(connected, "real track").candidates)
    slskd.auto_complete = False
    job = connected.request_download(good, alts=[_cand("second")])
    line = S.Transfer(transfer_id=job["transfer_id"], user=good.user, remote_path=good.remote_path, size=1,
                      state="Queued, Remotely")
    asked = []

    def request(c):
        asked.append(c.user)
        return S.Transfer(transfer_id="new", user=c.user, remote_path=c.remote_path, size=1, state="InProgress")
    monkeypatch.setattr(connected.adapter, "transfer_status", lambda t: line)
    monkeypatch.setattr(connected.adapter, "request_download", request)
    connected.poll_downloads()
    assert not asked                                                # only just joined the line
    monkeypatch.setattr(S, "STUCK_S", -1.0)
    connected.poll_downloads()
    assert asked == ["second"] and connected.db.job(job["id"])["remote_user"] == "second"
    connected.poll_downloads()
    assert asked == ["second"]                                      # nobody else left: it keeps its place


def test_retry_searches_for_another_copy(connected, monkeypatch):
    good = next(c for c in search_all(connected, "real track").candidates)
    monkeypatch.setattr(connected, "adapter_logged_in", lambda: False)      # kept in the Queue, like before 0.9.40
    with pytest.raises(ActionBlocked):
        connected.request_download(_cand("offline_guy"))
    monkeypatch.setattr(connected, "adapter_logged_in", lambda: True)
    jid = connected.jobs()[0]["id"]
    monkeypatch.setattr(connected, "_search_copies", lambda job: [good])
    assert connected.retry_download(jid)["remote_user"] == good.user
    connected.cancel(jid)


def test_retry_with_no_other_copy_takes_it_off_the_queue(connected, monkeypatch):
    monkeypatch.setattr(connected, "adapter_logged_in", lambda: False)
    with pytest.raises(ActionBlocked):
        connected.request_download(_cand("offline_guy"))
    monkeypatch.setattr(connected, "adapter_logged_in", lambda: True)
    monkeypatch.setattr(connected, "_search_copies", lambda job: [])
    with pytest.raises(ActionBlocked, match="taken off your queue"):
        connected.retry_download(connected.jobs()[0]["id"])
    assert connected.jobs() == []


def test_results_that_arrive_a_moment_late_are_read(connected, monkeypatch):
    a = connected.adapter
    late = [[], [], [{"username": "u", "hasFreeUploadSlot": True, "files": [{"filename": "x\\A - B.flac", "size": 9}]}]]

    def call(method, path, body=None, query=None):
        if path.endswith("/responses"):
            return late.pop(0)
        return {"state": "Completed, FileLimitReached", "fileCount": 20000, "responses": []}
    monkeypatch.setattr(a, "_call", call)
    assert len(a.search_results("s").candidates) == 1


# ------------------------------------------------------------------------------------------ Discover
def test_a_track_shows_even_when_no_clip_loads(page):
    def never(c, **kw):
        raise ActionBlocked("busy")
    page.svc.snippet_preview = never
    page.SPINS_READY = 0                                            # nothing loads ahead at all
    page._spin_patience.setInterval(50)
    played = []; page.preview.connect(played.append)
    page.add_row("Deep house", [_track(i, [f"u{i}"]) for i in range(4)])
    page._dig_again()
    assert "Finding" in page.spin_bar.title.text()
    assert _until(page.app, lambda: page.spin_bar.found is not None)
    assert "Finding" not in page.spin_bar.title.text() and played == [page.spin_bar.found.best]
    first = page.spin_bar.found.best.key
    page._dig_again()
    assert _until(page.app, lambda: page.spin_bar.found.best.key != first)      # and digging on moves on


def test_pressing_play_elsewhere_doesnt_use_up_tracks(page):
    def taken(c, **kw):
        raise S.PreviewTaken("yours wins")
    page.svc.snippet_preview = taken
    page.add_row("Deep house", [_track(1, ["u1", "u1b"])])
    page._spin_tried.clear(); page._spin_loading = 0
    page._prefetch_spins()
    assert _until(page.app, lambda: page._spin_loading == 0)
    assert not page._spin_tried


def test_dead_sources_leave_the_page_but_other_copies_stay(page):
    a, b = _track(1, ["gone"]), _track(2, ["gone", "here"])
    row = page.add_row("Deep house", [a, b])
    page.app.processEvents()
    page._tap_tile(row, row.tiles[1]); page.app.processEvents()
    page.svc.dead_sources.add("gone")
    page.drop_dead()
    assert [t.track for t in row.tiles] == [b] and b.best.user == "here"
    assert page._open_tile is row.tiles[0] and page.track_card.isVisible()       # the open card stays open
    page.svc.dead_sources.add("here"); page.drop_dead()
    assert row.tiles == [] and page._open_tile is None and not page.track_card.isVisible()


def test_era_rows_dont_wait_for_release_years(page, monkeypatch):
    from app.core import rows as R
    looked = []
    monkeypatch.setattr(R, "prefetch_years", lambda *a, **k: looked.append(1))
    monkeypatch.setattr(R, "era_rank", lambda engine, t, lo, hi: 0 if looked and t.title == "Track 2" else 1)
    row = page.add_row("Chicago", [])
    page._row_kind["Chicago"] = "ERA"; page._era_of = {"Chicago": {"name": "Chicago", "years": "1984–1990"}}
    page._loading = {"Chicago"}; page._pending = {"Chicago": 1}
    page._row_part("Chicago", [_track(1, ["a"]), _track(2, ["b"])], page.era)
    assert [t.track.title for t in row.tiles] == ["Track 1", "Track 2"]          # there at once
    assert _until(page.app, lambda: row.tiles[0].track.title == "Track 2")       # its own era first, once known


# ------------------------------------------------------------------------------------------ library
def test_library_row_reopens_however_it_was_closed(service, tmp_path):
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from app.ui.library_page import LibraryPage
    app = QApplication.instance() or QApplication([])
    for i in range(3):
        service.db.insert_job(id=f"j{i}", source_kind="manual", source_path=None, original_name=f"A{i} - T{i}.mp3",
                              state=J.PROMOTED, final_path=str(tmp_path / f"{i}.mp3"))
    p = LibraryPage(service); p.resize(1200, 800); p.show(); p.refresh(); app.processEvents()
    p._reveal = lambda: None

    def click(double=False):
        it = p.tree.topLevelItem(1)
        (QTest.mouseDClick if double else QTest.mouseClick)(p.tree.viewport(), Qt.LeftButton, Qt.NoModifier,
                                                           p.tree.visualItemRect(it).center())
        app.processEvents()
        return p._open_id is not None and p.panel is not None and it.isExpanded()
    for _ in range(3):
        assert click() is True
        assert click() is False
    assert click() is True
    p.btn_close.click(); app.processEvents()
    assert p._open_id is None and click() is True                  # the reported bug: this click did nothing
    p.tree.topLevelItem(1).setSelected(True)
    before = p._open_id
    click(double=True)
    it = p.tree.topLevelItem(1)
    assert (p._open_id is not None) == it.isExpanded(), before     # what we think and what's on screen agree
    p._collapse()
    p.tree.setCurrentItem(p.tree.topLevelItem(1)); app.processEvents()   # opened with the keyboard...
    assert p._open_id and click() is False                         # ...one click still closes it
    p.deleteLater(); app.sendPostedEvents(None, QEvent.DeferredDelete)
