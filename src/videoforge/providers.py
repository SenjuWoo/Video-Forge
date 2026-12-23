"""Provider detection for Video-Forge.

Detection is read-only: nothing here installs, downloads, launches a server or
changes another tool's configuration. A set environment variable is a decision
(same rule as AssetForge): only that file is probed, and a wrong path makes the
provider unavailable with the reason named.

Two depths of detection:

- `*_provider()` builds the full doctor/providers record and runs the tool's
  version flag to prove it starts. `all_providers()` runs those probes in
  parallel (yt-dlp's one-file build alone takes seconds on a cold start).
- `ffmpeg_tools()` / `yt_dlp_path()` only resolve paths, for the hot path of a
  media command: the real FFmpeg/yt-dlp run that follows fails loudly anyway,
  so paying a version probe on every command buys nothing.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

FFMPEG_HINT = "install FFmpeg (winget install Gyan.FFmpeg) or set FFMPEG_EXE (and FFPROBE_EXE)"
YTDLP_HINT = "winget install yt-dlp.yt-dlp  (or pip install yt-dlp), or set YTDLP_EXE"
HYPERFRAMES_HINT = "npm install -g hyperframes  (needs Node >= 22.19 and FFmpeg), or set HYPERFRAMES_EXE"
SPEECH_HINT = "assetforge audio-setup speech"
NODE_HINT = "winget install OpenJS.NodeJS.LTS (HyperFrames needs Node >= 22.19), or set NODE_EXE"


def first_line(argv: list[str], timeout: float = 30, env: dict[str, str] | None = None) -> str | None:
    """First non-empty output line of a command that exits 0, else None."""
    try:
        proc = subprocess.run(
            argv, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=timeout, stdin=subprocess.DEVNULL, env=env,
        )
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None
    if proc.returncode != 0:
        return None
    for line in (proc.stdout or proc.stderr or "").splitlines():
        if line.strip():
            return line.strip()
    return None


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
    return None, f"{name} not found on PATH (or set {env})"


def ffprobe_path(ffmpeg: str) -> str | None:
    """ffprobe for a given ffmpeg: FFPROBE_EXE if set (a decision), else beside ffmpeg, else PATH."""
    chosen = os.environ.get("FFPROBE_EXE")
    if chosen:
        return chosen if Path(chosen).is_file() else None
    sibling = Path(ffmpeg).with_name("ffprobe.exe" if ffmpeg.lower().endswith(".exe") else "ffprobe")
    if sibling.is_file():
        return str(sibling)
    return shutil.which("ffprobe")


def ffmpeg_tools() -> tuple[str | None, str | None, str]:
    """(ffmpeg, ffprobe, reason) by path resolution only; both must exist to be usable."""
    ffmpeg, reason = _resolve("FFMPEG_EXE", "ffmpeg")
    if not ffmpeg:
        return None, None, reason
    ffprobe = ffprobe_path(ffmpeg)
    if not ffprobe:
        if os.environ.get("FFPROBE_EXE"):
            return ffmpeg, None, f"FFPROBE_EXE is set to {os.environ['FFPROBE_EXE']!r}, which is not a file"
        return ffmpeg, None, f"ffprobe not found beside {ffmpeg} or on PATH (or set FFPROBE_EXE)"
    return ffmpeg, ffprobe, ""


def ffmpeg_provider() -> dict:
    ffmpeg, ffprobe, reason = ffmpeg_tools()
    version = first_line([ffmpeg, "-hide_banner", "-version"]) if ffmpeg else None
    if ffmpeg and version is None:
        reason = reason or "ffmpeg did not run or printed no version line"
    available = bool(ffmpeg and ffprobe and version)
    return {
        "id": "ffmpeg",
        "title": "FFmpeg + ffprobe",
        "kind": "cli",
        "required": True,
        "available": available,
        "version": version,
        "path": ffmpeg,
        "ffprobe": ffprobe,
        "reason": "" if available else reason,
        "capabilities": ["video.probe", "video.reframe", "video.platform_export", "audio.loudness",
                         "video.burn_captions", "video.thumbnail"],
        "use": "every media command; H.264 yuv420p output with +faststart",
        "install_hint": FFMPEG_HINT,
    }


def yt_dlp_path() -> tuple[str | None, str]:
    return _resolve("YTDLP_EXE", "yt-dlp")


def yt_dlp_provider() -> dict:
    path, reason = yt_dlp_path()
    version = first_line([path, "--version"]) if path else None
    if path and version is None:
        reason = "yt-dlp did not run or printed no version line"
    available = bool(path and version)
    return {
        "id": "yt-dlp",
        "title": "yt-dlp (source-footage ingest)",
        "kind": "cli",
        "required": False,
        "available": available,
        "version": version,
        "path": path,
        "reason": "" if available else reason,
        "capabilities": ["video.fetch"],
        "use": "videoforge fetch URL OUTDIR; optional ingest, never required to finish a clip",
        "install_hint": YTDLP_HINT,
    }


def node_provider() -> dict:
    path, reason = _resolve("NODE_EXE", "node")
    version = first_line([path, "--version"]) if path else None
    if path and version is None:
        reason = "node did not run or printed no version line"
    available = bool(path and version)
    return {
        "id": "node",
        "title": "Node.js runtime",
        "kind": "runtime",
        "required": False,
        "available": available,
        "version": version,
        "path": path,
        "reason": "" if available else reason,
        "capabilities": ["video.html_render"],
        "use": "HyperFrames' npm entry point runs on Node (videoforge render); no other command needs it",
        "install_hint": NODE_HINT,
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
    if p.suffix.lower() in (".mjs", ".js"):  # the package's own entry point, named directly
        node, _ = _resolve("NODE_EXE", "node")
        if node:
            return [node, str(p), *argv_args]
        raise ValueError("the hyperframes entry point needs Node.js; install Node >= 22.19 or set NODE_EXE")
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


def hyperframes_env() -> dict[str, str]:
    """The environment of every HyperFrames child: no telemetry, update check, self-update or skill
    install on someone else's behalf, and no warm process: its `check` and `snapshot` otherwise leave
    Node and Chrome running for five minutes with the project folder locked. A value the user set stays.

    The PRODUCER_ values make `render` encode after the capture, at normal priority and in one piece.
    By default it encodes during the capture with a below-normal FFmpeg, which gets no turn while other
    programs fill the CPU, so the render stands still with every frame captured."""
    env = dict(os.environ)
    for name in ("NO_TELEMETRY", "NO_UPDATE_CHECK", "NO_AUTO_INSTALL", "SKIP_SKILLS", "NO_WARM_CHECK"):
        env.setdefault(f"HYPERFRAMES_{name}", "1")
    env.setdefault("PRODUCER_ENABLE_STREAMING_ENCODE", "false")
    env.setdefault("PRODUCER_ENABLE_CHUNKED_ENCODE", "true")
    env.setdefault("PRODUCER_CHUNK_SIZE_FRAMES", "1000000")
    return env


def hyperframes_provider() -> dict:
    path, reason = _resolve("HYPERFRAMES_EXE", "hyperframes")
    version = None
    if path:
        try:
            version = first_line(hyperframes_argv(path, ["--version"]), env=hyperframes_env())
        except ValueError as exc:
            reason = str(exc)
        else:
            if version is None:
                reason = "hyperframes did not run or printed no version line"
    available = bool(path and version)
    return {
        "id": "hyperframes",
        "title": "HyperFrames (HTML-to-MP4)",
        "kind": "cli",
        "required": False,
        "available": available,
        "version": version,
        "path": path,
        "reason": "" if available else reason,
        "capabilities": ["video.html_render", "video.html_check", "video.html_snapshot"],
        "use": "videoforge check, snapshot and render PROJECT; needs Node >= 22.19 + FFmpeg, the first run "
               "downloads headless Chrome (~290 MB cache); detection never downloads",
        "install_hint": HYPERFRAMES_HINT,
    }


def whisper_runtime_provider() -> dict:
    """AssetForge's speech runtime, reused read-only for caption timings.

    Video-Forge never builds, installs or modifies that runtime; AssetForge's
    `audio-setup speech` owns it. Presence means the interpreter and its
    smoke-test marker both exist; the marker's package versions are reported.
    """
    home = Path(os.environ.get("ASSETFORGE_AUDIO_HOME") or (Path.home() / ".assetforge" / "audio"))
    env_dir = home / "envs" / "speech"
    python = env_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    marker = env_dir / "assetforge-runtime.json"
    available = python.is_file() and marker.is_file()
    version = None
    if available:
        reason = ""
        try:
            data = json.loads(marker.read_text(encoding="utf-8"))
            parts = [f"{k} {data[k]}" for k in ("transformers", "torch") if isinstance(data, dict) and data.get(k)]
            version = ", ".join(parts) or None
        except (OSError, ValueError):
            version = None  # the marker's presence is the contract; its contents are decoration
    elif python.is_file():
        reason = (f"speech runtime interpreter exists at {python} but its smoke-test marker is missing; "
                  f"run: {SPEECH_HINT}")
    else:
        reason = f"no AssetForge speech runtime at {env_dir}; run: {SPEECH_HINT}"
    return {
        "id": "whisper-runtime",
        "title": "Whisper via the AssetForge speech runtime (read-only reuse)",
        "kind": "runtime",
        "required": False,
        "available": available,
        "version": version,
        "path": str(python) if python.is_file() else None,
        "reason": reason,
        "capabilities": ["video.captions"],
        "use": "videoforge captions SRC OUT.srt reuses AssetForge's installed whisper-large-v3-turbo read-only; "
               "no second Whisper copy",
        "install_hint": SPEECH_HINT,
        "details": {"audio_home": str(home), "marker": str(marker), "marker_present": marker.is_file()},
    }


PROBES = (ffmpeg_provider, yt_dlp_provider, node_provider, whisper_runtime_provider, hyperframes_provider)


def all_providers() -> list[dict]:
    """Every provider record, probed in parallel, in a stable order."""
    with ThreadPoolExecutor(max_workers=len(PROBES)) as pool:
        return list(pool.map(lambda probe: probe(), PROBES))
