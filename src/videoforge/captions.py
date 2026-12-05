"""Captions from speech timings, reusing AssetForge's Whisper runtime read-only.

Video-Forge never builds a second Whisper runtime: `providers.
whisper_runtime_provider()` detects AssetForge's installed speech runtime
(interpreter + smoke-test marker under the AssetForge audio home), and this
module runs `captions_worker.py` inside that interpreter with an argument
list, exactly as AssetForge runs its own audio worker. FFmpeg (the required
provider) extracts the soundtrack to 16 kHz mono WAV first, because the
transformers ASR pipeline garbles anything else. The runtime is another
forge's tree: this module writes nothing there except taking the shared GPU
lock file (`gpu.lock` in the audio home) so a caption run and an AssetForge
audio job never hold the GPU at once.
"""

from __future__ import annotations

import contextlib
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

from . import media, providers

MODEL = "openai/whisper-large-v3-turbo"


def _timestamp(seconds: float, fmt: str) -> str:
    total_ms = max(0, int(round(float(seconds) * 1000)))
    hours, rem = divmod(total_ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    sep = "," if fmt == "srt" else "."
    return f"{hours:02d}:{minutes:02d}:{secs:02d}{sep}{ms:03d}"


def render_srt(segments: list[dict]) -> str:
    blocks = [
        f"{i}\n{_timestamp(s['start'], 'srt')} --> {_timestamp(s['end'], 'srt')}\n{s['text'].strip()}"
        for i, s in enumerate(segments, 1)
        if s["text"].strip()
    ]
    return "\n\n".join(blocks) + "\n" if blocks else ""


def render_vtt(segments: list[dict]) -> str:
    blocks = [
        f"{_timestamp(s['start'], 'vtt')} --> {_timestamp(s['end'], 'vtt')}\n{s['text'].strip()}"
        for s in segments
        if s["text"].strip()
    ]
    return "WEBVTT\n\n" + ("\n\n".join(blocks) + "\n" if blocks else "")


@contextlib.contextmanager
def _gpu_lock(audio_home: Path):
    """Best-effort take of AssetForge's shared GPU lock (`gpu.lock`).

    Two Whisper jobs on one GPU have crashed this machine class before, so a
    caption run waits briefly for the lock and refuses (run failure) rather
    than piling onto a busy card. If the lock file cannot be opened at all,
    the run proceeds unlocked: the lock protects the machine, it does not
    change the output.
    """
    path = audio_home / "gpu.lock"
    handle = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        handle = open(path, "a+b")  # noqa: SIM115 - held for the block, closed in finally
    except OSError:
        yield
        return
    locked = False
    try:
        import msvcrt

        handle.seek(0)
        deadline = time.monotonic() + 5
        while True:
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                locked = True
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise media.VideoError(
                        f"GPU busy: another AssetForge audio job holds {path}; retry when it finishes"
                    ) from None
                time.sleep(0.25)
        yield
    except ImportError:  # POSIX: fcntl.flock
        import fcntl

        fcntl.flock(handle, fcntl.LOCK_EX)
        locked = True
        yield
    finally:
        if locked:
            with contextlib.suppress(OSError):
                if os.name == "nt":
                    import msvcrt

                    msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(handle, fcntl.LOCK_UN)
        handle.close()


def _worker_env(audio_home: Path) -> dict:
    env = dict(os.environ)
    hf_home = audio_home / "hf"
    if hf_home.is_dir():
        env["HF_HOME"] = str(hf_home)
        snapshots = hf_home / "hub" / ("models--" + MODEL.replace("/", "--")) / "snapshots"
        cached = snapshots.is_dir() and any(child.is_dir() for child in snapshots.iterdir())
        # A fully cached model runs offline (no surprise 1.5 GB download);
        # a user-set HF_HUB_OFFLINE always wins, as in AssetForge.
        if cached and "HF_HUB_OFFLINE" not in env:
            env["HF_HUB_OFFLINE"] = "1"
    env.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    env.setdefault("TORCHDYNAMO_DISABLE", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env.setdefault("TOKENIZERS_PARALLELISM", "false")
    return env


def captions(src: Path, out: Path, fmt: str | None = None, language: str | None = None) -> dict:
    """Transcribe `src` to an SRT/VTT caption file at `out` (exit codes via media errors)."""
    media._require_input(src)
    if fmt is None:
        fmt = "vtt" if out.suffix.lower() == ".vtt" else "srt"
    if fmt not in ("srt", "vtt"):
        raise media.VideoError(f"caption format must be srt or vtt, not {fmt!r}")
    provider = providers.whisper_runtime_provider()
    if not provider["available"]:
        raise media.ProviderUnavailable(provider["reason"] or "the AssetForge speech runtime is not available")
    ffmpeg = providers.ffmpeg_provider()
    if not ffmpeg["available"]:
        raise media.ProviderUnavailable(ffmpeg["reason"] or "ffmpeg is not available")
    audio_home = Path(provider["details"]["audio_home"])
    python = provider["path"]
    worker = Path(__file__).with_name("captions_worker.py")

    with tempfile.TemporaryDirectory(prefix="videoforge-captions-") as tmp:
        work = Path(tmp)
        wav = work / "audio.wav"
        media._run(
            [ffmpeg["path"], "-v", "error", "-y", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000",
             "-c:a", "pcm_s16le", str(wav)],
            timeout=3600,
        )
        request = {"audio": str(wav), "language": language or ""}
        request_path = work / "request.json"
        request_path.write_text(json.dumps(request, indent=1), encoding="utf-8")
        with _gpu_lock(audio_home):
            try:
                proc = subprocess.run(
                    [python, "-I", str(worker), str(request_path)],
                    capture_output=True, text=True, encoding="utf-8", errors="replace",
                    timeout=3600, env=_worker_env(audio_home), cwd=work,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise media.VideoError(f"caption worker did not run: {exc}") from None
        try:
            result = json.loads((work / "result.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            tail = (proc.stderr or "").strip().splitlines()[-400:] if proc.stderr else []
            raise media.VideoError(
                f"caption worker wrote no result (exit {proc.returncode}): {' | '.join(tail)}"
            ) from None
        if not result.get("ok"):
            raise media.VideoError(f"caption worker failed: {result.get('error') or 'unknown error'}")
    segments = [
        {"start": float(c["start"]), "end": float(c["end"]), "text": c["text"].strip()}
        for c in result.get("chunks") or []
        if str(c.get("text") or "").strip()
    ]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_srt(segments) if fmt == "srt" else render_vtt(segments), encoding="utf-8")
    return {
        "source": str(src),
        "path": str(out),
        "format": fmt,
        "captions": len(segments),
        "segments": segments,
        "provider": "whisper-runtime",
        "model": MODEL,
        "worker_seconds": result.get("seconds"),
    }
