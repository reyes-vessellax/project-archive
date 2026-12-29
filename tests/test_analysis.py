"""Fixture matrix from spec section 11.1: each file type produces a truthful result."""
from __future__ import annotations

import pytest

from app.config import Settings
from app.core.analyzer import analyze
from app.media.probe import probe

from .conftest import ff, needs_ffmpeg

pytestmark = needs_ffmpeg


def run(path):
    import shutil, tempfile
    from pathlib import Path
    d = Path(tempfile.mkdtemp())
    try:
        staged = d / path.name
        shutil.copy(path, staged)
        return analyze(staged, Settings())
    finally:
        shutil.rmtree(d, ignore_errors=True)        # each run left ~1.5 MB behind (2 GB over many test runs)


def status(result, check_id):
    return next(c["status"] for c in result["checks"] if c["id"] == check_id)


def test_real_320_passes(fixtures):
    r = run(fixtures["mp3_320"])
    assert r["overall_status"] == "PASS", r["checks"]
    assert r["facts"]["bitrate_mode"] == "CBR"
    assert r["facts"]["bitrate_bps"] == 320000
    assert r["cutoff_hz"] > 19000
    assert r["spectrogram_path"]


def test_192_warns_with_numbers(fixtures):
    r = run(fixtures["mp3_192"])
    c = next(c for c in r["checks"] if c["id"] == "bitrate")
    assert c["status"] == "WARN" and "192 kbps" in c["message"] and "320 kbps" in c["message"]


def test_fake_320_flagged_by_spectrum(fixtures):
    r = run(fixtures["fake_320"])
    assert status(r, "bitrate") == "PASS"          # it really is encoded at 320...
    assert status(r, "spectrum") == "WARN"         # ...but the spectrum gives it away
    assert r["cutoff_hz"] < 17500


def test_wav_from_mp3_warns_but_never_claims_master(fixtures):
    r = run(fixtures["fake_wav"])
    assert status(r, "spectrum") == "WARN"
    text = " ".join(c["message"] for c in r["checks"]).lower()
    for claim in ("verified", "authentic", "true master", "original master", "genuine lossless"):
        assert claim not in text


def test_vbr_not_called_cbr(fixtures):
    r = run(fixtures["vbr"])
    assert r["facts"]["bitrate_mode"] == "VBR"
    assert "VBR" in next(c["message"] for c in r["checks"] if c["id"] == "bitrate")


def test_renamed_extension_detected(fixtures):
    r = run(fixtures["renamed"])
    assert r["facts"]["container"] == "mp3"
    assert status(r, "format") == "WARN"


@pytest.mark.parametrize("key", ["trunc_mp3", "trunc_wav"])
def test_truncated_files_fail(fixtures, key):
    r = run(fixtures[key])
    assert status(r, "decode") == "FAIL", r["checks"]
    assert r["overall_status"] == "FAIL"


@pytest.mark.parametrize("key", ["random"])
def test_garbage_fails_without_crash(fixtures, key):
    r = run(fixtures[key])
    assert r["overall_status"] == "FAIL"


@pytest.mark.parametrize("key", ["flac", "aiff", "source_wav"])
def test_lossless_formats_pass(fixtures, key):
    r = run(fixtures[key])
    assert r["overall_status"] == "PASS", r["checks"]
    assert r["facts"]["bit_depth"] == 16


def test_mono_and_short_warn(fixtures):
    assert status(run(fixtures["mono"]), "channels") == "WARN"
    assert status(run(fixtures["short"]), "duration") == "WARN"


def test_probe_reports_unknown_not_zero(fixtures):
    f = probe(fixtures["mp3_320"])
    assert f.bit_depth is None                     # MP3 has no bit depth: unknown, never 0


def _drum_wav(path, seconds=40):
    """Noise bursts with real top end, the way hats have (steady pink noise is too quiet up there)."""
    import wave
    import numpy as np
    rng = np.random.default_rng(3); sr = 44100
    y = rng.normal(0, 0.12, (seconds * sr, 2)) * (0.15 + (np.arange(seconds * sr) % (sr // 4) < sr // 12))[:, None]
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())
    return path


@pytest.mark.parametrize("kbps", ["320k", "256k", "192k", "128k"])
def test_lossless_made_from_an_mp3_is_flagged(tmp_path, kbps):
    src = _drum_wav(tmp_path / "real.wav")
    ff("-i", str(src), "-c:a", "libmp3lame", "-b:a", kbps, str(tmp_path / "x.mp3"))
    ff("-i", str(tmp_path / "x.mp3"), "-c:a", "flac", "-sample_fmt", "s16", str(tmp_path / "fake.flac"))
    r = run(tmp_path / "fake.flac")
    assert status(r, "spectrum") == "WARN" and r["overall_status"] == "WARN"
    assert status(r, "checksum") == "PASS"                    # it is a fake, not a damaged file


def test_real_lossless_and_a_real_320_are_not_flagged(tmp_path):
    src = _drum_wav(tmp_path / "real.wav")
    ff("-i", str(src), "-c:a", "flac", str(tmp_path / "real.flac"))
    ff("-i", str(src), "-c:a", "libmp3lame", "-b:a", "320k", str(tmp_path / "real.mp3"))
    for name in ("real.wav", "real.flac", "real.mp3"):
        assert status(run(tmp_path / name), "spectrum") == "PASS", name


def test_flac_that_no_longer_matches_its_checksum(tmp_path):
    from app.media.decode import flac_checksum_ok
    src = _drum_wav(tmp_path / "real.wav", 35)
    good = tmp_path / "good.flac"; ff("-i", str(src), "-c:a", "flac", str(good))
    assert flac_checksum_ok(good) is True and flac_checksum_ok(src) is None
    raw = bytearray(good.read_bytes()); raw[26] ^= 0xFF       # first byte of the stored checksum
    bad = tmp_path / "bad.flac"; bad.write_bytes(raw)
    assert status(run(bad), "checksum") == "WARN"
    raw[26:42] = bytes(16); bad.write_bytes(raw)              # no checksum stored: nothing to say
    assert flac_checksum_ok(bad) is None
    tagged = tmp_path / "tagged.flac"; tagged.write_bytes(b"ID3\x04\x00\x00\x00\x00\x00\x0a" + bytes(10) + good.read_bytes())
    assert flac_checksum_ok(tagged) is True
