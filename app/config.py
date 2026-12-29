"""Paths and default settings. Works the same on macOS and Windows."""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path

# The product name, in ONE place: DigMart (brand guide, 2026-11). Earlier placeholders are in PREVIOUS_NAMES so
# existing installs migrate; every visible use of the name reads this constant (window title, dialogs, engine, data folder).
APP_NAME = "DigMart"
APP_SLUG = "DigMart"                      # for file and artifact names that shouldn't carry a space
APP_VERSION = "0.9.38"                     # keep in step with pyproject.toml; the build names the artifact with it
try:                                      # CI writes app/_build.py with the run number: every push is a new version
    from ._build import BUILD as APP_BUILD  # type: ignore
except ImportError:
    APP_BUILD = 0
FULL_VERSION = f"{APP_VERSION}.{APP_BUILD}" if APP_BUILD else APP_VERSION   # what the updater compares
# The bundled download engine is slskd (https://github.com/slskd/slskd, AGPL-3.0), shipped unmodified and renamed
# "<APP_NAME> Engine". Its version, in ONE place: the builds (CI and local) and the shipped licence notes read this.
# To move to a new engine release, see docs/ENGINE_UPDATES.md.
ENGINE_NAME = "slskd"
ENGINE_VERSION = "0.26.2"
ENGINE_SOURCE_URL = f"https://github.com/slskd/slskd/tree/{ENGINE_VERSION}"
# The hosted accounts backend (beta). Empty = this build keeps accounts on the machine only, as before.
# BACKEND_URL is the Supabase project address (https://<project>.supabase.co) and BACKEND_KEY its *publishable*
# key (safe to ship: the database's own rules decide what a user may touch). NEVER put the secret/service key here.
# Set up: docs/BETA_BACKEND.md. Developers can point a run at a test project with the two environment variables.
BACKEND_URL = os.environ.get("DIGMART_BACKEND_URL", "")
BACKEND_KEY = os.environ.get("DIGMART_BACKEND_KEY", "")
PREVIOUS_NAMES = ("Pied Piper", "DEADWAX", "Project Archive")   # earlier placeholders; existing installs are migrated from them


def data_dir() -> Path:
    """Private per-user application data folder (database, staging/quarantine, engine)."""
    override = os.environ.get("PROJECT_ARCHIVE_DATA")
    if override:
        return Path(override)
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    current = base / APP_NAME
    if not current.exists():
        for old in PREVIOUS_NAMES:                # keep the user's account, history and engine identity
            prev = base / old
            if prev.is_dir():
                try:
                    prev.rename(current)
                except OSError:
                    return prev
                break
    return current


def bulk_dir(name: str) -> Path:
    """Where a folder of audio (quarantine, the engine's downloads) lives. Windows: %LOCALAPPDATA%, because
    %APPDATA% is the *roaming* profile and on managed PCs it's copied to the server at every sign-out. An install
    that already keeps the folder in the roaming data folder carries on using it (the database holds paths into it).
    Elsewhere, and whenever PROJECT_ARCHIVE_DATA is set: inside data_dir()."""
    roaming = data_dir() / name
    if sys.platform != "win32" or os.environ.get("PROJECT_ARCHIVE_DATA") or roaming.exists():
        return roaming
    local = os.environ.get("LOCALAPPDATA")
    return Path(local) / APP_NAME / name if local else roaming


BULK_FOLDERS = ("staging", "client")      # the folders bulk_dir() may move out of the roaming profile


def default_library_dir() -> Path:
    return Path.home() / "Music"


DOWNLOADS_SUBFOLDER = APP_NAME        # approved downloads go to <library>/<APP_NAME>/, created on first download


@dataclass
class Settings:
    library_dir: str = str(default_library_dir())
    incoming_dir: str = ""                    # watched folder; empty = off
    staging_dir: str = ""                     # empty = <data_dir>/staging
    mp3_min_kbps: int = 320                   # warn below this (CBR)
    vbr_min_avg_kbps: int = 220               # warn below this average (VBR)
    retention_hours: int = 24                 # unused: tracks no longer expire (kept so old settings files load)
    discover_era: str = ""                    # what Discover digs: "" = everything, else an era key (core/eras.py)
    max_file_mb: int = 2048
    max_duration_minutes: int = 240
    extensions: list[str] = field(default_factory=lambda: ["mp3", "wav", "flac", "aiff", "aif"])
    ffmpeg_path: str = ""                     # empty = bundled copy, then PATH
    max_concurrent_analyses: int = 5
    playlist_folders: bool = True             # batch downloads go to <library>/<app>/<playlist name>/
    online_lookup: bool = True                # look up cover art / label / genre by artist + title
    embed_cover: bool = True                  # write the cover into the file saved to the library (off: quicker CDJ loading)
    keep_spectrograms: int = 100              # library spectrograms kept on disk (~0.8 MB each); older ones are redrawn on demand          # analysis slots; further tracks wait in the queue
    setup_done: bool = False                  # first-run setup (library folder + sharing) completed
    theme: str = "light"                      # light | dark
    volume: float = 0.8                       # player volume 0..1, remembered across sessions
    firewall_notice_shown: bool = False       # legacy flag (0.2/0.3.0-0.3.3); kept so old settings still load
    firewall_done_for: str = ""               # engine path we last confirmed a firewall rule for (or the user declined)
    tour_done: bool = False                   # first-launch walkthrough finished or skipped
    share_folder: str = ""                    # opt-in: a folder to share back on Soulseek (empty = off)
    listen_port: int = 0                      # the engine's Soulseek port; picked once (49152-65535) and kept
    upnp: bool = True                         # ask the router to open that port (UPnP) so results reach us directly
    send_crash_reports: bool = True           # hosted builds: after a crash, send the log on the next start
    port_help_shown: bool = False             # the one-time "your router didn't open the port" notice was shown
    # Advanced only. By default the app runs its own bundled copy of slskd (the Soulseek engine) with a
    # generated API key and a generated Soulseek login; the user never sees any of it.
    use_own_slskd: bool = False               # point the app at an slskd the user already runs instead
    slskd_url: str = "http://127.0.0.1:5030"
    slskd_api_key: str = ""
    slskd_downloads_dir: str = ""             # the folder that slskd saves finished downloads into
    soulseek_own_username: str = ""           # use the user's own Soulseek account (password in the credential store)

    def staging_root(self) -> Path:
        return Path(self.staging_dir) if self.staging_dir else bulk_dir("staging")

    def downloads_dir(self) -> Path:
        """Where approved tracks land: one tidy folder inside the user's library, named after the app.
        If the user pointed the library at that folder itself, don't nest another one."""
        lib = Path(self.library_dir)
        return lib if lib.name.lower() == DOWNLOADS_SUBFOLDER.lower() else lib / DOWNLOADS_SUBFOLDER

    @property
    def own_slskd_configured(self) -> bool:
        return self.use_own_slskd and bool(self.slskd_api_key.strip())

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Settings":
        known = {k: v for k, v in d.items() if k in cls.__dataclass_fields__}
        return cls(**known)
