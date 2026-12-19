"""Look and feel (design v5): two palettes, one stylesheet, bundled typefaces.

Everything visual is a token here so that light and dark share one layout. Pages set `objectName`s
and dynamic properties (e.g. `tag="Good"`) and the stylesheet does the rest.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QFontDatabase

FONT_DIR = Path(__file__).resolve().parent / "fonts"
SANS = "Open Sans"            # body and UI (DigMart brand guide: Open Sans Regular)
DISPLAY = "Poppins"           # headlines, numbers that should feel bold, brand (Poppins Bold / SemiBold)
MONO = "IBM Plex Mono"        # measured values and labels

# DigMart brand: black #000000, crimson #DC143C, yellow #FFD700, white #FFFFFF.
# Light: crimson leads (yellow text on white is unreadable). Dark: true black with yellow leading, like the logo.
# Verdict colours stay green / amber / red so Good / Have a look / Broken read at a glance.
PALETTES = {
    "light": dict(bg="#f6f4ef", panel="#fbfaf7", line="#e4e0d7", text="#141414", muted="#5f5a50", faint="#8a857a",
                  accent="#dc143c", soft="#fdedf0", sel="#b3102f", sel_text="#ffffff", keep_sel_colours=False, pass_="#1f8a4c", warn="#a8650f", fail="#a3162f", bar="#ebe7de",
                  on_text="#ffffff", accent_text="#ffffff", brand_yellow="#ffd700",
                  nav_bg="#151515", nav_text="#ffd24a", cta_bg="#151515", cta_text="#ffd24a",
                  disp_bg="#161616", disp_line="#2c2c2c", disp_text="#ffb000", disp_label="#8a8476", disp_sub="#b08d4a"),
    "dark": dict(bg="#000000", panel="#0f0f0f", line="#262626", text="#ffffff", muted="#a3a3a3", faint="#6e6e6e",
                 accent="#ffd700", soft="#211c00", sel="#a50f2d", sel_text="#ffffff", keep_sel_colours=False, pass_="#4cc38a", warn="#f0a742", fail="#ff5a6e", bar="#1f1f1f",
                 on_text="#000000", accent_text="#000000", brand_yellow="#ffd700",
                 nav_bg="#1c1c1c", nav_text="#ffd24a", cta_bg="#ffd700", cta_text="#000000",
                 disp_bg="#141414", disp_line="#2e2e2e", disp_text="#ffb000", disp_label="#8a8476", disp_sub="#b08d4a"),
}

# Word tags shown on queue rows and checks (design v5 wording).
TAG_COLOUR = {"Down": "accent", "Check": "text", "Wait": "faint", "Good": "pass_", "Look": "warn", "Broken": "fail",
              "No club": "fail", "Error": "fail", "Done": "pass_", "Gone": "faint"}
GRADE_WORD = {"PASS": "Good", "WARN": "Look", "FAIL": "Broken", "CLUB": "No club"}
GRADE_LONG = {"PASS": "Good", "WARN": "Have a look", "FAIL": "Broken", "CLUB": "Not club-ready"}


def grade(a: dict) -> str:
    """The track's grade: the file checks (PASS / WARN / FAIL), except that a sound file that won't work in a club
    (out of phase, or decks can't load it) is "CLUB", never "Good". Reyes: "it says good, but it's not a good track"."""
    status = a.get("overall_status") or "WARN"
    if status != "FAIL" and (a.get("club") or {}).get("ready") is False:
        return "CLUB"
    return status


def load_fonts() -> None:
    if not FONT_DIR.is_dir():
        return
    for f in FONT_DIR.glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(f))


def colours(theme: str) -> dict:
    return PALETTES.get(theme, PALETTES["light"])


def stylesheet(theme: str) -> str:
    c = colours(theme)
    sans = f'"{SANS}", "Segoe UI", system-ui, sans-serif'
    display = f'"{DISPLAY}", "{SANS}", "Segoe UI", system-ui, sans-serif'
    mono = f'"{MONO}", "Consolas", monospace'
    tags = "\n".join(
        f'QLabel#tag[tag="{word}"], QLabel#count[tag="{word}"], QLabel#verdict[tag="{word}"] {{ color: {c[key]}; }}'
        for word, key in TAG_COLOUR.items()
    )

    def _rgba(hexc: str, a: float) -> str:
        h = hexc.lstrip("#")
        return f"rgba({int(h[0:2], 16)}, {int(h[2:4], 16)}, {int(h[4:6], 16)}, {a})"
    tags += "\n" + "\n".join(                                  # queue rows: the tag as a coloured pill
        f'QWidget#row QLabel#tag[tag="{word}"] {{ background: {_rgba(c[key], 0.16)}; }}'
        for word, key in TAG_COLOUR.items() if c[key].startswith("#") and len(c[key]) == 7
    )
    # a hovered or selected queue row is the brand dark red: every word on it white, the pill a white outline
    lit = [f'QWidget#row[{p}="true"]' for p in ("hot", "selected")]
    rowlit = "\n".join(
        [f'{r} QLabel, {r} QLabel#muted, {r} QLabel#mono, {r} QLabel#nowplaying, {r} QPushButton#x '
         f'{{ color: {c["sel_text"]}; }}' for r in lit]
        + [f'{r} QLabel#tag[tag="{word}"] {{ color: {c["sel_text"]}; background: rgba(255, 255, 255, 0.18); }}'
           for r in lit for word in TAG_COLOUR])
    return f"""
* {{ font-family: {sans}; font-size: 13px; color: {c['text']}; }}
QMainWindow, QDialog {{ background-color: {c['bg']}; }}
QWidget#page, QWidget#root {{ background: transparent; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QToolTip {{ background: {c['panel']}; color: {c['text']}; border: 1px solid {c['line']}; padding: 4px 8px; }}

/* now playing bar (one player for the whole app) */
QFrame#nowplaying {{ background: {c['disp_bg']}; border-top: 1px solid {c['disp_line']}; }}
QFrame#nowplaying QLabel {{ background: transparent; color: #f2f2f0; }}
QFrame#nowplaying QLabel#bartitle {{ font-family: {display}; font-size: 15px; font-weight: 700; }}
QFrame#nowplaying QLabel#faint {{ color: {c['disp_label']}; }}
QFrame#nowplaying QLabel#mono {{ color: {c['disp_text']}; font-size: 13px; }}
QFrame#nowplaying QSlider::groove:horizontal {{ height: 4px; background: #2c2c2c; border-radius: 2px; }}
QFrame#nowplaying QSlider::sub-page:horizontal {{ background: {c['disp_text']}; border-radius: 2px; }}
QFrame#nowplaying QSlider::handle:horizontal {{ width: 12px; height: 12px; margin: -4px 0; border-radius: 6px; background: {c['disp_text']}; }}
QFrame#nowplaying QSlider::handle:horizontal:hover {{ background: #ffd36b; }}
QPushButton#barplay {{ background: {c['disp_text']}; color: {c['disp_bg']}; border: none; border-radius: 18px; padding: 0; min-width: 36px; max-width: 36px; min-height: 36px; max-height: 36px; }}
QPushButton#barplay:hover {{ background: #ffd36b; }}
QPushButton#barplay:pressed {{ background: #e09a00; }}
QPushButton#barstop {{ background: transparent; border: 1px solid #3a3a3a; border-radius: 15px; padding: 0; min-width: 30px; max-width: 30px; min-height: 30px; max-height: 30px; }}
QPushButton#barstop:hover {{ border-color: {c['disp_text']}; }}

/* batch (design v6) */
QFrame#dropzone {{ background: {c['panel']}; border: 1px dashed {c['faint']}; border-radius: 3px; }}
QPlainTextEdit#bare {{ background: transparent; border: none; padding: 4px 2px; font-size: 14px; }}
QFrame#bcard {{ background: {c['panel']}; border: 1px solid {c['line']}; border-radius: 3px; }}
QFrame#bcard:hover {{ border-color: {c['faint']}; }}
QFrame#bcard[selected="true"] {{ background: {c['soft']}; border: 1px solid {c['accent']}; }}
QLabel#svc {{ font-family: {mono}; font-size: 10px; font-weight: 600; letter-spacing: 1.5px; }}
QLabel#cardtitle {{ font-family: {display}; font-size: 15px; font-weight: 700; }}
QFrame#stat {{ background: {c['panel']}; border: 1px solid {c['line']}; border-radius: 3px; }}
QLabel#statnum {{ font-family: {mono}; font-size: 26px; font-weight: 600; }}
QFrame#trow {{ border: none; border-bottom: 1px solid {c['line']}; }}
QLabel#rowtitle {{ font-weight: 600; font-size: 14px; }}
QLabel#fmt {{ font-family: {mono}; font-size: 11px; border: 1px solid {c['line']}; border-radius: 3px; padding: 2px 7px; }}
QLabel#pill {{ font-size: 12px; font-weight: 700; border-radius: 3px; padding: 3px 10px; background: {c['bar']}; color: {c['muted']}; }}
QLabel#pill[tone="pass_"] {{ background: {c['soft']}; color: {c['pass_']}; }}
QLabel#pill[tone="accent"] {{ background: {c['soft']}; color: {c['accent']}; }}
QLabel#pill[tone="fail"] {{ color: {c['fail']}; }}

/* sidebar (design v6) */
QWidget#sidebar {{ background: transparent; border-right: 1px solid {c['line']}; }}

/* top bar */
QWidget#topbar {{ background: {c['bg']}; }}
QLabel#brandname {{ font-family: {display}; font-weight: 700; font-size: 21px; color: {c['text']}; letter-spacing: -0.4px; }}
QPushButton#tab {{ background: none; border: none; border-bottom: 2px solid transparent; border-radius: 0; padding: 0 2px 6px 2px; min-height: 40px; color: {c['faint']}; font-weight: 600; font-size: 14px; }}
QPushButton#tab:hover {{ color: {c['text']}; }}
QPushButton#tab[active="true"] {{ color: {c['text']}; border-bottom: 2px solid {c['accent']}; }}
QPushButton#avatar {{ background: {c['accent']}; color: {c['accent_text']}; border: none; border-radius: 16px; padding: 0; min-width: 32px; max-width: 32px; min-height: 32px; max-height: 32px; font-weight: 800; font-size: 12px; }}
QLabel#status {{ color: {c['muted']}; }}
QLabel#statusdot {{ font-size: 16px; }}

/* text roles */
QLabel#h1 {{ font-family: {display}; font-size: 30px; font-weight: 700; }}
QLabel#h2 {{ font-size: 15px; font-weight: 700; }}
QLabel#big {{ font-family: {display}; font-size: 34px; font-weight: 700; }}
QLabel#muted {{ color: {c['muted']}; }}
QLabel#faint {{ color: {c['faint']}; }}
QLabel#mono {{ font-family: {mono}; font-size: 12px; color: {c['muted']}; }}
QFrame#display {{ background: {c['disp_bg']}; border: 1px solid {c['disp_line']}; border-radius: 3px; }}
QFrame#display QLabel {{ background: transparent; }}
QLabel#disptag {{ font-family: {mono}; font-size: 10px; letter-spacing: 2px; color: {c['disp_label']}; }}
QLabel#tile, QLabel#tilekey {{ font-family: {mono}; font-size: 28px; font-weight: 500; color: {c['disp_text']}; }}
QLabel#tilesm {{ font-family: {mono}; font-size: 18px; font-weight: 500; color: {c['disp_text']}; }}
QLabel#dispsub {{ font-family: {mono}; font-size: 11px; color: {c['disp_sub']}; }}
QLabel#monotext {{ font-family: {mono}; font-size: 13px; }}
QLabel#steplight {{ font-size: 18px; font-weight: 800; color: {c['faint']}; }}
QLabel#steplight[tag="Good"] {{ color: {c['pass_']}; }}
QLabel#steplight[tag="Down"] {{ color: {c['accent']}; }}
QLabel#steplight[tag="Broken"] {{ color: {c['fail']}; }}
QLabel#steplight[tag="Wait"] {{ color: {c['faint']}; }}
QLabel#tag {{ font-family: {mono}; font-size: 10px; font-weight: 500; letter-spacing: 1px; color: {c['faint']}; }}
{tags}
QLabel#tag[tag="Good"], QLabel#tag[tag="Look"], QLabel#tag[tag="Broken"], QLabel#tag[tag="Error"], QLabel#tag[tag="Down"] {{ font-weight: 700; }}
QLabel#verdict[tag="Error"] {{ color: {c['fail']}; }}
QProgressBar[tag="Error"]::chunk {{ background: {c['fail']}; }}
QWidget#row[tag="Error"] {{ border-left: 3px solid {c['fail']}; }}
QLabel#count {{ font-family: {display}; font-size: 26px; font-weight: 700; }}
QLabel#count[tag="Good"] {{ color: {c['pass_']}; }}
QLabel#count[tag="Look"] {{ color: {c['warn']}; }}
QLabel#count[tag="Broken"] {{ color: {c['fail']}; }}
QLabel#verdict {{ font-family: {display}; font-size: 22px; font-weight: 700; }}
QLabel#verdict[tag="Good"] {{ color: {c['pass_']}; }}
QLabel#verdict[tag="Look"] {{ color: {c['warn']}; }}
QLabel#verdict[tag="Broken"] {{ color: {c['fail']}; }}

/* inputs */
QLineEdit {{ background: transparent; border: none; border-bottom: 1px solid {c['line']}; padding: 8px 2px; font-size: 15px; selection-background-color: {c['accent']}; }}
QLineEdit:focus {{ border-bottom: 1px solid {c['accent']}; }}
QLineEdit#hero {{ font-family: {display}; font-size: 28px; font-weight: 600; padding: 12px 2px; }}
QLineEdit#filter {{ background: {c['panel']}; border: 1px solid {c['line']}; border-radius: 3px; padding: 8px 12px; font-size: 14px; }}
QLineEdit#filter:focus {{ border: 1px solid {c['accent']}; }}
QLineEdit#monoinput {{ font-family: {mono}; font-size: 13px; }}
QPlainTextEdit {{ background: {c['panel']}; border: 1px solid {c['line']}; border-radius: 3px; padding: 10px 12px; font-size: 14px; }}
QPlainTextEdit:focus {{ border: 1px solid {c['accent']}; }}
QSpinBox {{ background: transparent; border: none; border-bottom: 1px solid {c['line']}; padding: 6px 2px; font-size: 15px; }}
QCheckBox {{ spacing: 10px; font-size: 14px; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border: 1px solid {c['faint']}; border-radius: 3px; background: {c['panel']}; }}
QCheckBox::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']}; }}
QComboBox {{ background: transparent; border: none; border-bottom: 1px solid {c['line']}; padding: 6px 2px; font-size: 15px; }}
QComboBox QAbstractItemView {{ background: {c['panel']}; border: 1px solid {c['line']}; selection-background-color: {c['soft']}; }}

/* buttons */
QPushButton {{ font-weight: 700; font-size: 14px; border-radius: 3px; padding: 0 20px; min-height: 44px; }}
QPushButton#primary {{ background: {c['cta_bg']}; color: {c['cta_text']}; border: none; }}
QPushButton#primary:hover {{ background: {c['accent']}; color: {c['accent_text']}; }}
QPushButton#primary:disabled {{ background: {c['bar']}; color: {c['faint']}; }}
QPushButton#accent {{ background: {c['accent']}; color: {c['accent_text']}; border: none; }}
QPushButton#accent:hover {{ background: {c['text']}; color: {c['on_text']}; }}
QPushButton#ghost {{ background: {c['panel']}; color: {c['text']}; border: 1px solid {c['line']}; border-radius: 3px; min-height: 40px; max-height: 40px; font-size: 13px; }}
QPushButton#ghost:hover {{ border-color: {c['accent']}; }}
QPushButton#danger {{ background: {c['panel']}; color: {c['fail']}; border: 1px solid {c['line']}; }}
QPushButton#danger:hover {{ border-color: {c['fail']}; }}
QPushButton#link {{ background: none; border: none; color: {c['text']}; font-weight: 600; font-size: 13px; min-height: 0; padding: 4px 0; text-align: left; }}
QPushButton#link:hover {{ color: {c['muted']}; }}
QPushButton#small {{ min-height: 30px; max-height: 30px; padding: 0 14px; font-size: 12px; border-radius: 3px; background: {c['accent']}; color: {c['accent_text']}; border: none; }}
QPushButton#small:hover {{ background: {c['text']}; color: {c['on_text']}; }}
QPushButton#play {{ background: {c['accent']}; color: {c['accent_text']}; border: none; border-radius: 13px; font-size: 10px; padding: 0; min-width: 26px; max-width: 26px; min-height: 26px; max-height: 26px; }}
QPushButton#play:hover {{ background: {c['text']}; color: {c['bg']}; }}
QPushButton#pillbtn {{ background: transparent; color: {c['pass_']}; border: 1px solid {c['pass_']}; border-radius: 3px; padding: 0 8px; min-height: 26px; max-height: 26px; font-size: 11px; font-weight: 700; letter-spacing: 0.5px; }}
QPushButton#pillbtn:hover {{ background: {c['pass_']}; color: #ffffff; }}
QPushButton#pillbtn[armed="true"] {{ background: {c['accent']}; border-color: {c['accent']}; color: {c['accent_text']}; }}
QFrame#trowdrop {{ background: {c['panel']}; border-top: 1px dashed {c['line']}; }}
QPushButton#altrow {{ background: transparent; border: none; text-align: left; padding: 0 8px; min-height: 26px; max-height: 26px; font-family: "IBM Plex Mono"; font-size: 12px; color: {c['text']}; border-radius: 3px; }}
QPushButton#altrow:hover {{ background: {c['soft']}; }}
QPushButton#altrow:disabled {{ color: {c['accent']}; font-weight: 600; }}
QLabel#loadtitle {{ font-size: 20px; font-weight: 600; color: {c['text']}; letter-spacing: 0.2px; }}
QLabel#pip {{ background: {c['line']}; border-radius: 4px; }}
QLabel#pip[state="busy"] {{ background: {c['accent']}; }}
QLabel#pip[state="done"] {{ background: {c['pass_']}; }}
QLabel#pip[state="skip"] {{ background: {c['faint']}; }}
QLabel#pip[state="fail"] {{ background: {c['fail']}; }}
QPushButton#zoom {{ background: {c['panel']}; color: {c['text']}; border: 1px solid {c['line']}; border-radius: 3px; padding: 0; min-height: 0; font-size: 14px; font-weight: 600; }}
QPushButton#zoom:hover {{ border-color: {c['accent']}; }}
QPushButton#zoom:disabled {{ color: {c['faint']}; border-color: {c['bar']}; }}
QPushButton#x {{ min-height: 0; padding: 0; border: none; background: none; color: {c['faint']}; font-size: 15px; font-weight: 500; min-width: 18px; max-width: 18px; max-height: 18px; }}
QPushButton#x:hover {{ color: {c['fail']}; }}
QPushButton#chip {{ background: {c['panel']}; border: 1px solid {c['line']}; border-radius: 3px; padding: 0 12px; min-height: 30px; max-height: 30px; font-size: 12px; font-weight: 600; color: {c['text']}; }}
QPushButton#chip:checked {{ background: {c['soft']}; border-color: {c['accent']}; color: {c['accent']}; }}
QPushButton#navitem {{ background: none; border: none; border-radius: 3px; text-align: left; padding: 9px 12px; min-height: 0; color: {c['muted']}; font-weight: 600; font-size: 14px; }}
QPushButton#navitem:hover {{ color: {c['text']}; }}
QPushButton#navitem[active="true"] {{ background: {c['nav_bg']}; color: {c['nav_text']}; }}

/* rows and lists */
QWidget#row {{ background: transparent; border-bottom: 1px solid {c['line']}; }}
QWidget#row[hot="true"] {{ background: {c['sel']}; border-radius: 3px; }}
QWidget#row[hot="true"] QLabel {{ color: {c['sel_text']}; }}
QWidget#row[flash="true"] {{ background: {c['pass_']}22; border-color: {c['pass_']}; }}
QWidget#row QLabel#tag {{ border-radius: 9px; padding: 2px 0; font-size: 10px; qproperty-alignment: AlignCenter; }}
QWidget#row[selected="true"] {{ background: {c['sel']}; border-radius: 3px; }}
QWidget#row[selected="true"] QLabel {{ color: {c['sel_text']}; }}
QProgressBar {{ background: {c['bar']}; border: none; border-radius: 2px; max-height: 3px; min-height: 3px; }}
QProgressBar::chunk {{ background: {c['text']}; border-radius: 2px; }}
QProgressBar[tag="Down"]::chunk {{ background: {c['accent']}; }}
QProgressBar[tag="Good"]::chunk {{ background: {c['pass_']}; }}
QProgressBar[tag="Look"]::chunk {{ background: {c['warn']}; }}
QProgressBar[tag="Broken"]::chunk {{ background: {c['fail']}; }}
QProgressBar[tag="Wait"]::chunk {{ background: {c['bar']}; }}
QFrame#rule {{ background: {c['line']}; max-height: 1px; min-height: 1px; border: none; }}
QFrame#card {{ background: {c['soft']}; border-radius: 3px; }}
QFrame#conncard {{ background: {c['panel']}; border: 1px solid {c['line']}; border-radius: 3px; }}
QFrame#card[tag="Good"] {{ background: {c['panel']}; border: 1px solid {c['line']}; border-left: 4px solid {c['pass_']}; }}
QFrame#card[tag="Look"] {{ background: {c['panel']}; border: 1px solid {c['line']}; border-left: 4px solid {c['warn']}; }}
QFrame#card[tag="Broken"] {{ background: {c['panel']}; border: 1px solid {c['line']}; border-left: 4px solid {c['fail']}; }}
QFrame#dropcard {{ background: {c['panel']}; border: 1px solid {c['line']}; border-left: 4px solid {c['sel']}; border-top: none; }}
/* Discover */
QFrame#tile {{ background: {c['panel']}; border: 1px solid {c['line']}; border-top: 3px solid {c['line']}; border-radius: 3px; }}
QFrame#tile:hover {{ border-color: {c['line']}; border-top-color: {c['accent']}; background: {c['panel']}; }}
QLabel#tiletitle {{ font-family: {display}; font-size: 16px; font-weight: 700; }}
QLabel#tilemeta {{ font-family: {mono}; font-size: 11px; letter-spacing: 0.5px; color: {c['accent']}; }}
QLabel#section {{ font-family: {display}; font-size: 20px; font-weight: 700; margin-top: 6px; }}
QFrame#spin {{ background: {c['panel']}; border: 1px solid {c['line']}; border-left: 4px solid {c['accent']}; border-radius: 3px; }}
QLabel#spintitle {{ font-family: {display}; font-size: 26px; font-weight: 700; }}
QLabel#spinartist {{ font-size: 17px; color: {c['muted']}; }}
QLabel#copyline {{ font-family: {mono}; font-size: 12px; font-weight: 700; color: {c['pass_']}; }}
QFrame#spinbar {{ background: {c['panel']}; border: 1px solid {c['line']}; border-left: 4px solid {c['accent']}; border-radius: 3px; }}
QLabel#spinbartitle {{ font-family: {display}; font-size: 18px; font-weight: 700; }}
QLabel#rowtitle {{ font-family: {display}; font-size: 20px; font-weight: 700; }}
/* Discover, editorial: masthead, the Dig the crate lead panel, section heads, era panels */
QLineEdit#searchbar {{ background: {c['panel']}; border: 2px solid {c['text']}; border-radius: 3px; padding: 12px 16px;
    font-family: {display}; font-size: 20px; font-weight: 600; }}
QLineEdit#searchbar:focus {{ border-color: {c['accent']}; }}
QLabel#emptyBig {{ font-family: {display}; font-size: 18px; font-weight: 700; color: {c['text']}; }}
QLabel#nowplaying {{ color: {c['accent']}; font-size: 17px; font-weight: 700; padding: 0 2px; }}
QLabel#pagetitle {{ font-family: {display}; font-size: 40px; font-weight: 800; letter-spacing: -1px; }}
QLabel#mast {{ font-family: {display}; font-size: 44px; font-weight: 800; letter-spacing: -1px; }}
QFrame#mastRule {{ background: {c['text']}; border: none; }}
QFrame#secRule {{ background: {c['text']}; border: none; }}
QLabel#issue {{ font-family: {mono}; font-size: 11px; letter-spacing: 1.5px; color: {c['muted']}; }}
QLabel#issueB {{ font-family: {display}; font-size: 13px; font-weight: 600; }}
QLineEdit#mastsearch {{ background: {c['panel']}; border: 1px solid {c['line']}; padding: 9px 12px; font-size: 14px; }}
QLineEdit#mastsearch:focus {{ border: 1px solid {c['accent']}; }}
QLabel#strap {{ font-family: {mono}; font-size: 11px; letter-spacing: 1.5px; color: {c['muted']}; }}
QLabel#secTitle {{ font-family: {display}; font-size: 28px; font-weight: 800; letter-spacing: -0.5px; }}
QLabel#secTag {{ font-family: {mono}; font-size: 11px; letter-spacing: 1.5px; color: {c['accent']}; }}
QLabel#secIntro {{ font-size: 14px; color: {c['muted']}; }}
QLabel#styleTitle {{ font-family: {display}; font-size: 22px; font-weight: 800; }}
QLabel#styleBlurb {{ font-size: 14px; color: {c['muted']}; }}
QLabel#tileNum {{ background: #111111; color: #ffd700; font-family: {display}; font-size: 12px; font-weight: 800; padding: 2px 7px; }}
QFrame#hero {{ background: {c['disp_bg']}; border: 1px solid {c['disp_line']}; border-radius: 3px; }}
QFrame#hero QLabel {{ background: transparent; color: #f5f3ee; }}
QLabel#heroLive {{ font-family: {mono}; font-size: 11px; font-weight: 700; letter-spacing: 2px; color: #ffffff; background: #dc143c; padding: 4px 8px; }}
QFrame#hero QLabel#heroLive {{ background: #dc143c; color: #ffffff; }}
QFrame#hero QLabel#heroKicker {{ font-family: {mono}; font-size: 12px; letter-spacing: 1.5px; color: #ffd700; }}
QFrame#hero QLabel#heroTitle {{ font-family: {display}; font-size: 32px; font-weight: 800; letter-spacing: -1px; color: #f5f3ee; }}
QFrame#hero QLabel#heroBy {{ font-family: {display}; font-size: 16px; font-weight: 600; color: #f5f3ee; }}
QFrame#hero QLabel#heroDek {{ font-size: 14px; color: #d8d2c5; }}
QFrame#hero QLabel#heroChip {{ font-family: {mono}; font-size: 11px; letter-spacing: 1px; border: 1px solid #3a3733; padding: 3px 8px; color: #f5f3ee; }}
QFrame#hero QLabel#heroChip[ok="true"] {{ border-color: #2fbf6a; color: #2fbf6a; }}
QFrame#hero QLabel#heroMono {{ font-family: {mono}; font-size: 11px; letter-spacing: 1.5px; color: #8f897d; }}
QFrame#hero QLabel#miniTitle {{ font-family: {display}; font-size: 13px; font-weight: 600; color: #f5f3ee; }}
QFrame#hero QLabel#miniArtist {{ font-size: 12px; color: #a7a093; }}
QPushButton#heroPlay {{ background: #ffd700; color: #111111; border: none; border-radius: 2px; padding: 0 22px; min-height: 38px; max-height: 38px; font-family: {display}; font-size: 14px; font-weight: 700; }}
QPushButton#heroPlay:hover {{ background: #ffe34d; }}
QPushButton#heroDig {{ background: #dc143c; color: #ffffff; border: none; border-radius: 2px; padding: 0 22px; min-height: 38px; max-height: 38px; font-family: {display}; font-size: 14px; font-weight: 700; }}
QPushButton#heroDig:hover {{ background: #f0244c; }}
QPushButton#heroGhost {{ background: transparent; color: #f5f3ee; border: 1px solid #3a3733; border-radius: 2px; padding: 0 20px; min-height: 38px; max-height: 38px; font-family: {display}; font-size: 14px; font-weight: 600; }}
QPushButton#heroGhost:hover {{ border-color: #ffd700; color: #ffd700; }}
QPushButton#heroPlay:disabled, QPushButton#heroDig:disabled, QPushButton#heroGhost:disabled {{ background: #26241f; color: #6b665d; border-color: #26241f; }}
QFrame#eraPanel {{ background: {c['disp_bg']}; border: 1px solid {c['disp_line']}; border-radius: 3px; }}
QFrame#eraPanel QLabel {{ background: transparent; color: #f5f3ee; }}
QFrame#eraPanel QLabel#eraYears {{ font-family: {display}; font-size: 58px; font-weight: 800; letter-spacing: -2px; color: #ffd700; }}
QFrame#eraPanel QLabel#eraName {{ font-family: {display}; font-size: 24px; font-weight: 800; }}
QFrame#eraPanel QLabel#eraBlurb {{ font-size: 14px; color: #cfc9bd; }}
QFrame#eraPanel QLabel#muted {{ color: #a7a093; }}
QFrame#eraPanel QLabel#fmtbadge {{ color: #4cc38a; }}
QFrame#eraPanel QLabel#secTag, QFrame#eraPanel QLabel#tilemeta {{ color: #ffd700; }}
QFrame#eraPanel QLabel#tileNum {{ color: #ffd700; }}
QFrame#eraPanel QWidget#page {{ background: transparent; }}
/* a card opened inside an era panel is an ordinary card again: the panel's light-on-dark text must not leak into it */
QFrame#eraPanel QFrame#spin QLabel, QFrame#eraPanel QFrame#spinbar QLabel {{ color: {c['text']}; }}
QFrame#eraPanel QFrame#spin QLabel#spinartist, QFrame#eraPanel QFrame#spin QLabel#muted, QFrame#eraPanel QFrame#spinbar QLabel#muted,
QFrame#eraPanel QFrame#spin QLabel#mono {{ color: {c['muted']}; }}
QFrame#eraPanel QFrame#spin QLabel#faint, QFrame#eraPanel QFrame#spinbar QLabel#faint {{ color: {c['faint']}; }}
QFrame#eraPanel QFrame#spin QLabel#tilemeta, QFrame#eraPanel QFrame#spin QLabel#secTag, QFrame#eraPanel QFrame#spinbar QLabel#tilemeta {{ color: {c['accent']}; }}
QFrame#eraPanel QFrame#spin QLabel#copyline, QFrame#eraPanel QFrame#spin QLabel#fmtbadge {{ color: {c['pass_']}; }}
QFrame#eraPanel QScrollArea {{ background: transparent; }}
/* the track card opened inside an era panel is a normal card again (its own background): normal ink, not the era's light/yellow */
QFrame#eraPanel QFrame#spin QLabel {{ color: {c['text']}; }}
QFrame#eraPanel QFrame#spin QLabel#spinartist, QFrame#eraPanel QFrame#spin QLabel#muted {{ color: {c['muted']}; }}
QFrame#eraPanel QFrame#spin QLabel#tilemeta {{ color: {c['accent']}; }}
QFrame#eraPanel QFrame#spin QLabel#copyline, QFrame#eraPanel QFrame#spin QLabel#fmtbadge {{ color: {c['pass_']}; }}
QFrame#ghost {{ background: {c['bar']}; border-radius: 3px; }}
QLabel#fmtbadge {{ font-family: {mono}; font-size: 10px; font-weight: 700; letter-spacing: 1px; color: {c['pass_']}; }}
QPushButton#arrow {{ background: {c['panel']}; border: 1px solid {c['line']}; border-radius: 15px; min-width: 30px; max-width: 30px; min-height: 30px; max-height: 30px; font-size: 18px; font-weight: 700; color: {c['text']}; padding: 0 0 2px 0; }}
QPushButton#arrow:hover {{ border-color: {c['accent']}; color: {c['accent']}; }}
QPushButton#arrow:disabled {{ color: {c['line']}; border-color: {c['line']}; }}
QPushButton#genre {{ background: {c['panel']}; border: 1px solid {c['line']}; border-radius: 17px; padding: 0 16px;
    min-height: 34px; max-height: 34px; font-family: {display}; font-size: 13px; font-weight: 600; color: {c['text']}; }}
QPushButton#genre:hover {{ border-color: {c['accent']}; }}
QPushButton#genre:checked {{ background: {c['accent']}; border-color: {c['accent']}; color: {c['accent_text']}; }}
QLabel#clubbadge {{ font-family: {mono}; font-size: 11px; font-weight: 700; border-radius: 9px; padding: 3px 9px; }}
QLabel#clubhead {{ font-family: {mono}; font-size: 12px; font-weight: 700; letter-spacing: 1px; }}
QFrame#cover {{ background: transparent; border: none; border-bottom: 3px solid transparent; }}
QFrame#cover[open="true"] {{ border-bottom: 3px solid {c['accent']}; }}

QLabel#covertitle {{ font-family: {display}; font-size: 14px; font-weight: 700; }}
QFrame#mixrow {{ background: {c['panel']}; border: 1px solid {c['line']}; border-left: 3px solid {c['accent']}; border-radius: 3px; }}
QPushButton#pulse {{ background: {c['sel']}; color: {c['sel_text']}; border: none; border-radius: 3px; padding: 0 16px; min-height: 34px; max-height: 34px; font-size: 13px; font-weight: 700; }}
QPushButton#pulse:hover {{ background: {c['accent']}; color: {c['accent_text']}; }}
QFrame#menu {{ background: {c['panel']}; border: 1px solid {c['line']}; border-radius: 3px; }}
QPushButton#menuitem {{ background: none; border: none; border-radius: 3px; text-align: left; padding: 10px 14px; min-height: 0; font-weight: 600; font-size: 14px; }}
QPushButton#menuitem:hover {{ background: {c['soft']}; }}

/* tables */
QTreeWidget {{ background: transparent; border: none; alternate-background-color: transparent; outline: 0; }}
QTreeWidget::item {{ padding: 9px 4px; border-bottom: 1px solid {c['line']}; }}
QTreeWidget#booth::item {{ padding: 5px 6px; }}
QTreeWidget#booth::item:hover {{ background: {c['sel']}; color: {c['sel_text']}; }}
QTreeWidget::item:hover {{ background: {c['sel']}; color: {c['sel_text']}; }}
QTreeWidget::item:selected {{ background: {c['sel']}; color: {c['sel_text']}; }}
QHeaderView {{ background: transparent; border: none; }}
QHeaderView::section {{ background: transparent; border: none; border-bottom: 1px solid {c['line']}; padding: 6px 4px; font-family: {mono}; font-size: 10px; letter-spacing: 1px; color: {c['faint']}; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {c['bar']}; border-radius: 3px; min-height: 30px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:vertical[idle="true"] {{ background: transparent; }}
QScrollBar::handle:vertical[idle="true"] {{ background: transparent; }}
QScrollBar:horizontal {{ background: transparent; height: 8px; }}
QScrollBar::handle:horizontal {{ background: {c['bar']}; border-radius: 3px; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
QSplitter::handle {{ background: transparent; }}
QMessageBox {{ background: {c['panel']}; }}
QMessageBox QPushButton {{ min-height: 36px; padding: 0 16px; border: 1px solid {c['line']}; background: transparent; }}
{rowlit}
"""


def repolish_tree(widget) -> None:
    """repolish() the widget and everything inside it (a row whose highlight changes: its words change colour too)."""
    from PySide6.QtWidgets import QWidget
    for w in [widget] + widget.findChildren(QWidget):
        repolish(w)


def repolish(widget) -> None:
    """Re-apply the stylesheet after a dynamic property (tag=, active=) changes."""
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()
