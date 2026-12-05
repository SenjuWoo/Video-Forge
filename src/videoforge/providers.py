"""Provider detection for Video-Forge.

Detection is read-only: nothing here installs, downloads, launches a server or
changes another tool's configuration. A set environment variable is a decision
(same rule as AssetForge): only that file is probed, and a wrong path makes the
provider unavailable with the reason named.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path


def _version_of(cmd: str, args: tuple[str, ...] = ("--version",), timeout: float = 30) -> str | None:
    try:
        proc = subprocess.run(
            [cmd, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    text = (proc.stdout or proc.stderr or "").strip().splitlines()
    return text[0].strip() if text else None


def _resolve(env: str, name: str) -> tuple[str | None, str]:
    """Return (path, reason). A set env var pointing at a missing file is unavailable, never bypassed."""
    chosen = os.environ.get(env)
    if chosen:
        if Path(chosen).is_file():
            return chosen, ""
        return None, f"{env} is set to {chosen!r}, which is not a file"
    found = shutil.which(name)
    if found:
        return found, ""
    return None, f"not found on PATH (or set {env})"


def ffmpeg_provider() -> dict:
    path, reason = _resolve("FFMPEG_EXE", "ffmpeg")
    version = _version_of(path) if path else None
    if path and version is None:
        path, reason = None, "ffmpeg ran but printed no version line"
    return {
        "id": "ffmpeg",
        "title": "FFmpeg",
        "kind": "cli",
        "required": True,
        "available": bool(path),
        "version": version,
        "path": path,
        "reason": reason,
        "capabilities": ["video.reframe", "video.platform_export", "audio.loudness"],
        "use": "every command except doctor/providers; H.264 yuv420p output with +faststart",
    }


def ffprobe_path(ffmpeg: str) -> str | None:
    sibling = Path(ffmpeg).with_name("ffprobe.exe" if ffmpeg.lower().endswith(".exe") else "ffprobe")
    if sibling.is_file():
        return str(sibling)
    return shutil.which("ffprobe")


def yt_dlp_provider() -> dict:
    path, reason = _resolve("YTDLP_EXE", "yt-dlp")
    version = _version_of(path) if path else None
    if path and version is None:
        path, reason = None, "yt-dlp ran but printed no version line"
    return {
        "id": "yt-dlp",
        "title": "yt-dlp (source-footage ingest)",
        "kind": "cli",
        "required": False,
        "available": bool(path),
        "version": version,
        "path": path,
        "reason": reason if path else reason or "not installed",
        "capabilities": ["video.fetch"],
        "use": "videoforge fetch URL OUTDIR; optional ingest, never required to finish a clip",
        "install_hint": "winget install yt-dlp.yt-dlp  (or pip install yt-dlp into this forge's venv)",
    }


def node_provider() -> dict:
    path, reason = _resolve("NODE_EXE", "node")
    version = _version_of(path) if path else None
    return {
        "id": "node",
        "title": "Node.js runtime",
        "kind": "runtime",
        "required": False,
        "available": bool(path),
        "version": version,
        "path": path,
        "reason": reason,
        "capabilities": ["video.html_render"],
        "use": "HyperFrames' npm entry point runs on Node (videoforge render); no other command needs it",
    }


def hyperframes_argv(path: str, args: list[str]) -> list[str]:
    """Argv that runs HyperFrames without a shell.

    A Windows npm install puts a `hyperframes.cmd` shim on PATH, and
    CreateProcess cannot run batch files. The shim only forwards to
    `bin/hyperframes.mjs`, so when that entry sits in either standard npm
    layout (global: `<prefix>/node_modules/hyperframes/...`, project-local:
    `node_modules/.bin/../hyperframes/...`) the argv is `[node, entry, ...]`
    and no cmd.exe re-parsing happens. Anything else is refused loudly
    instead of being shell-quoted into existence.
    """
    p = Path(path)
    argv_args = [str(a) for a in args]
    if p.suffix.lower() in (".cmd", ".bat"):
        for cand in (
            p.parent / "node_modules" / "hyperframes" / "bin" / "hyperframes.mjs",
            p.parent.parent / "hyperframes" / "bin" / "hyperframes.mjs",
        ):
            if cand.is_file():
                node, _ = _resolve("NODE_EXE", "node")
                if node:
                    return [node, str(cand), *argv_args]
                raise ValueError(
                    "hyperframes is an npm shim and needs Node.js to run its entry point; "
                    "install Node >= 22.19 or set NODE_EXE"
                )
        raise ValueError(
            f"cannot run the hyperframes shim at {p} without a shell: its "
            "bin/hyperframes.mjs was not found beside it (expected an npm global or "
            "project-local install)"
        )
    return [str(p), *argv_args]


def _version_of_argv(argv: list[str], timeout: float = 30) -> str | None:
    try:
        proc = subprocess.run(
            argv, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout
        )
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None
    text = (proc.stdout or proc.stderr or "").strip().splitlines()
    return text[0].strip() if text else None


def hyperframes_provider() -> dict:
    path, reason = _resolve("HYPERFRAMES_EXE", "hyperframes")
    version = None
    if path:
        try:
            version = _version_of_argv(hyperframes_argv(path, ["--version"]))
        except ValueError as exc:
            reason = str(exc)
        if path and version is None and not reason:
            reason = "hyperframes ran but printed no version line"
    available = bool(path) and version is not None
    if path and not available and reason == "not found on PATH (or set HYPERFRAMES_EXE)":
        reason = "hyperframes ran but printed no version line"
    return {
        "id": "hyperframes",
        "title": "HyperFrames (HTML-to-MP4)",
        "kind": "cli",
        "required": False,
        "available": available,
        "version": version,
        "path": path,
        "reason": "" if available else (reason or "not installed"),
        "capabilities": ["video.html_render"],
        "use": "videoforge render PROJECT OUT.mp4; needs Node >= 22.19 + FFmpeg, first render downloads headless Chrome (~290 MB cache); detection never downloads",
        "install_hint": "npm install -g hyperframes  (needs Node >= 22.19 and FFmpeg)",
    }


def whisper_runtime_provider() -> dict:
    """AssetForge's speech runtime, reused read-only for future caption timings.

    Video-Forge never builds, installs or modifies that runtime; AssetForge's
    `audio-setup speech` owns it. Presence only means the interpreter and its
    smoke-test marker both exist.
    """
    home = Path(os.environ.get("ASSETFORGE_AUDIO_HOME") or (Path.home() / ".assetforge" / "audio"))
    env_dir = home / "envs" / "speech"
    python = env_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    marker = env_dir / "assetforge-runtime.json"
    available = python.is_file() and marker.is_file()
    if available:
        reason = ""
    elif python.is_file():
        reason = f"speech runtime interpreter exists at {python} but its smoke-test marker is missing; run: assetforge audio-setup speech"
    else:
        reason = f"no AssetForge speech runtime at {env_dir}; run: assetforge audio-setup speech"
    return {
        "id": "whisper-runtime",
        "title": "Whisper via the AssetForge speech runtime (read-only reuse)",
        "kind": "runtime",
        "required": False,
        "available": available,
        "version": None,
        "path": str(python) if python.is_file() else None,
        "reason": reason,
        "capabilities": ["video.captions"],
        "use": "videoforge captions SRC OUT.srt reuses AssetForge's installed whisper-large-v3-turbo read-only; no second Whisper copy",
        "details": {"audio_home": str(home), "marker": str(marker), "marker_present": marker.is_file()},
    }


def all_providers() -> list[dict]:
    return [
        ffmpeg_provider(),
        yt_dlp_provider(),
        node_provider(),
        whisper_runtime_provider(),
        hyperframes_provider(),
    ]


def get(provider_id: str) -> dict | None:
    for provider in all_providers():
        if provider["id"] == provider_id:
            return provider
    return None
