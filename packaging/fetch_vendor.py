"""Fetch the third-party binaries DigMart bundles (FFmpeg, slskd), each checked against packaging/vendor.lock.json.

    python packaging/fetch_vendor.py windows-x64      # or macos-arm64

Every push to main is signed and auto-installed on every user's machine, so nothing downloaded here may be trusted
on the host's word: a file whose SHA-256 differs from the lock stops the build. Output layout (what build.py reads):
    vendor/ffmpeg/ffmpeg[.exe], ffprobe[.exe], FFMPEG-LICENSE.txt
    vendor/slskd/<APP_NAME> Engine[.exe] + the rest of slskd's release (its LICENSE included)
Standard library only, so it runs before `pip install`.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import stat
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCK = Path(__file__).with_name("vendor.lock.json")


class Mismatch(RuntimeError):
    pass


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def download(url: str, want: str, into: Path, opener=urllib.request.urlopen) -> Path:
    if not url.startswith("https://"):
        raise Mismatch(f"not https: {url}")
    dest = into / url.rsplit("/", 1)[-1]
    req = urllib.request.Request(url, headers={"User-Agent": "DigMart-build"})
    with opener(req, timeout=300) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    got = sha256(dest)
    if got != want.lower():
        dest.unlink(missing_ok=True)
        raise Mismatch(f"{url}\n  expected sha256 {want}\n  got           {got}\nRefusing to bundle it.")
    print(f"ok  {dest.name}  {got[:16]}…", flush=True)
    return dest


def _find(z: zipfile.ZipFile, name: str) -> zipfile.ZipInfo:
    hits = [i for i in z.infolist() if not i.is_dir() and i.filename.replace("\\", "/").rsplit("/", 1)[-1] == name]
    if not hits:
        raise Mismatch(f"{name} not found in the archive")
    return min(hits, key=lambda i: i.filename.count("/"))          # the shallowest copy (e.g. bin/ffmpeg.exe)


def _executable(p: Path) -> None:
    p.chmod(p.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def fetch(platform: str, root: Path = ROOT, opener=urllib.request.urlopen) -> None:
    lock = json.loads(LOCK.read_text("utf-8"))
    sys.path.insert(0, str(root))
    from app.config import APP_NAME, ENGINE_VERSION
    if lock["slskd_version"] != ENGINE_VERSION:
        raise Mismatch(f"vendor.lock.json pins slskd {lock['slskd_version']} but ENGINE_VERSION is {ENGINE_VERSION}")
    spec = lock["platforms"][platform]
    ff_dir, sk_dir = root / "vendor" / "ffmpeg", root / "vendor" / "slskd"
    for d in (ff_dir, sk_dir):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for item in spec["ffmpeg"]:
            got = download(item["url"], item["sha256"], tmp, opener)
            if "save_as" in item:
                shutil.copyfile(got, ff_dir / item["save_as"])
                continue
            with zipfile.ZipFile(got) as z:
                for src, dst in item["take"].items():
                    with z.open(_find(z, src)) as s, open(ff_dir / dst, "wb") as d:
                        shutil.copyfileobj(s, d)
                    if dst.startswith(("ffmpeg", "ffprobe")):
                        _executable(ff_dir / dst)
        sk = spec["slskd"]
        got = download(sk["url"], sk["sha256"], tmp, opener)
        with zipfile.ZipFile(got) as z:
            for info in z.infolist():                               # same no-escape rule as the app's updater
                target = (sk_dir / info.filename).resolve()
                if sk_dir.resolve() not in target.parents:
                    raise Mismatch(f"slskd archive entry escapes its folder: {info.filename}")
            z.extractall(sk_dir)
    binary = sk_dir / sk["binary"]
    if not binary.is_file():
        raise Mismatch(f"{sk['binary']} not found after extracting slskd")
    # prompts (firewall, Task Manager) show the executable's name, and users don't know what slskd is
    engine = sk_dir / (f"{APP_NAME} Engine" + (".exe" if binary.suffix == ".exe" else ""))
    binary.rename(engine)
    _executable(engine)
    print(f"vendor ready for {platform}: FFmpeg {lock['ffmpeg_version']}, slskd {lock['slskd_version']}", flush=True)


def main(argv: list[str]) -> int:
    lock = json.loads(LOCK.read_text("utf-8"))
    if len(argv) != 1 or argv[0] not in lock["platforms"]:
        print(f"usage: fetch_vendor.py {{{','.join(lock['platforms'])}}}", file=sys.stderr)
        return 2
    try:
        fetch(argv[0])
    except Mismatch as e:
        print(f"VENDOR CHECK FAILED: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
