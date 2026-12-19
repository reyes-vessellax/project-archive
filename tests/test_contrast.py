"""Every piece of text must be readable on what's behind it, in light and in dark mode.

Draws the real window on each page in both themes and measures each label, button and checkbox as drawn:
the commonest colour is the background, the colour furthest from it is the text. A card opened inside one
of Discover's (always dark) era panels used to show cream text on a cream card in light mode."""
import os
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.test_soulseek import connected, slskd  # noqa: F401
from tests.test_workflow import needs_ffmpeg

MIN_RATIO = 2.4            # faint helper marks (the sidebar +) sit near 2.5; unreadable text sits near 1
# deliberately quiet: placeholders drawn as texture, not to be read
QUIET = {"ghost"}


def _lum(rgb):
    def ch(v):
        v /= 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def _ratio(a, b):
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def measure(img, rect):
    """(background, text, contrast) of one widget as drawn, or None if nothing is drawn in it."""
    from collections import Counter
    cols = Counter()
    for y in range(max(rect.top(), 0), min(rect.bottom() + 1, img.height())):
        for x in range(max(rect.left(), 0), min(rect.right() + 1, img.width())):
            c = img.pixelColor(x, y)
            cols[(c.red() // 8 * 8, c.green() // 8 * 8, c.blue() // 8 * 8)] += 1
    if len(cols) < 2:
        return None
    bg = cols.most_common(1)[0][0]
    total = sum(cols.values())
    ink = [(c, n) for c, n in cols.items() if n >= 3]
    fg = max(ink, key=lambda cn: _ratio(cn[0], bg))[0]
    return bg, fg, _ratio(fg, bg)


def audit(win, app, where: str) -> list[str]:
    from PySide6.QtCore import QPoint, QRect
    from PySide6.QtWidgets import QAbstractButton, QLabel
    for _ in range(4):
        app.processEvents()
    img = win.grab().toImage()
    bad = []
    for w in win.findChildren(QLabel) + win.findChildren(QAbstractButton):
        text = (w.text() or "").strip()
        if not text or not w.isVisibleTo(win) or not w.isEnabled() or w.objectName() in QUIET:
            continue
        if isinstance(w, QLabel) and w.pixmap() is not None and not w.pixmap().isNull():
            continue
        r = QRect(w.mapTo(win, QPoint(0, 0)), w.size()).intersected(win.rect())
        seen = w.visibleRegion().boundingRect()
        if r.width() < 6 or r.height() < 6 or seen.width() < w.width() or seen.height() < w.height():
            continue                                          # clipped by a scroll area: measured when in view
        m = measure(img, r)
        if m and m[2] < MIN_RATIO:
            bad.append(f"{where}: {type(w).__name__}#{w.objectName()} {text[:28]!r} text {m[1]} on {m[0]} = {m[2]:.1f}")
    return bad


@needs_ffmpeg
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_all_text_is_readable(connected, fixtures, theme):
    from PySide6.QtWidgets import QApplication
    from app.adapters.base import Candidate
    from app.core.crates import CrateTrack
    from app.ui.discover_page import EraPanel
    from app.ui.main_window import MainWindow
    app = QApplication.instance() or QApplication([])
    s = connected.settings; s.setup_done = True; s.tour_done = True; s.theme = theme; connected.save_settings(s)
    connected.accounts.sign_up("T", "t@example.com", "correct-horse-battery")
    a = connected.stage(fixtures["mp3_320"]); connected.analyze(a["id"])
    b = connected.stage(fixtures["mp3_192"]); connected.analyze(b["id"]); connected.promote(b["id"], override_warning=True)
    w = MainWindow(connected); w.resize(1400, 900); w.show()

    def spin(sec=0.25):
        end = time.monotonic() + sec
        while time.monotonic() < end:
            app.processEvents(); time.sleep(0.01)
    spin(0.4); w.refresh(); spin()
    bad = []
    for key in ("queue", "ready", "search", "library", "batch", "wishlist"):
        w._tab(key); spin()
        bad += audit(w, app, f"{theme}/{key}")
    w._open_settings() if hasattr(w, "_open_settings") else w.pages.setCurrentWidget(w.settings); spin()
    bad += audit(w, app, f"{theme}/settings")

    # Discover: rows filled, then a track's card opened in an ordinary row and inside an era panel
    w._tab("discover"); spin()
    d = w.discover

    def track(i):
        c = Candidate("soulseek", "u", f"x\\A{i} - T{i}.flac", 42_000_000, display_name=f"A{i} - T{i}.flac", artist=f"A{i}",
                      title=f"T{i}", extension="flac", length_s=400, free_slot=True)
        return CrateTrack(artist=f"Phuture {i}", title=f"Rise from Your Grave {i}", mix="", best=c, alts=[c, c])
    for row in d.rows.values():
        row.fill([track(i) for i in range(6)])
    spin()
    bad += audit(w, app, f"{theme}/discover")
    era_rows = [p.findChild(type(next(iter(d.rows.values())))) for p in d.findChildren(EraPanel)]
    plain = next(r for r in d.rows.values() if r not in era_rows)
    assert era_rows, "no era panel on Discover"
    for name, row in (("card in a row", plain), ("card in an era panel", era_rows[0])):
        tile = row.tiles[0] if hasattr(row, "tiles") else row.findChildren(type(d).__mro__[0])[0]
        d._tap_tile(row, tile); spin(0.3)
        d.home_view.ensureWidgetVisible(d.track_card, 0, 40); spin(0.2)
        assert d.track_card.isVisibleTo(w)
        bad += audit(w, app, f"{theme}/discover, {name}")
        d._close_card(); spin(0.1)
    w.close(); w.deleteLater(); spin(0.1)
    assert not bad, "hard to read:\n" + "\n".join(sorted(set(bad)))
