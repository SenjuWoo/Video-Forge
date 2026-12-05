"""Editorial finishing through FFmpeg: probe, loudness, reframe and platform exports.

Every function takes the ffmpeg path (the `ffmpeg` provider) and returns a
JSON-able dict. Outputs are H.264 yuv420p mp4 with +faststart unless noted:
that plays in browsers and on every platform player. 4:2:0 needs even
dimensions, so every size here is even.

This module deliberately does not do asset-video (seamless loops, exact-length
retimes, timecode strips, frames for atlases) — that stays in AssetForge's
`video` commands, whose outputs feed engines and wallpaper scenes.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from fractions import Fraction
from pathlib import Path

from . import providers

ENCODE = ["-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
ASPECT_SIZES = {"9:16": (1080, 1920), "16:9": (1920, 1080), "1:1": (1080, 1080)}
PLATFORM_PRESETS = {
    "shorts": {"size": (1080, 1920), "fit": "crop", "target_lufs": -14.0},
    "reels": {"size": (1080, 1920), "fit": "crop", "target_lufs": -14.0},
    "youtube": {"size": (1920, 1080), "fit": "crop", "target_lufs": -14.0},
}


class VideoError(RuntimeError):
    """A run failure (exit 6): FFmpeg/yt-dlp failed, or the input has no usable stream."""

    code = 6
    kind = "run_failed"


class ProviderUnavailable(VideoError):
    code = 4
    kind = "provider_unavailable"


class InputMissing(VideoError):
    code = 3
    kind = "input_missing"


def _run(cmd: list[str], timeout: float = 3600) -> str:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        raise VideoError(f"{Path(cmd[0]).name} did not finish within {timeout:g} s") from None
    except OSError as exc:
        raise VideoError(f"cannot run {cmd[0]}: {exc}") from None
    if proc.returncode != 0:
        tail = (proc.stderr or "").strip()[-400:] or f"exit code {proc.returncode}, no message"
        raise VideoError(f"{Path(cmd[0]).name} failed: {tail}")
    return proc.stdout


def _number(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _require_input(src: Path) -> None:
    if not src.is_file():
        raise InputMissing(f"input not found: {src}")


def info(ffmpeg: str, src: Path) -> dict:
    """Size, frame rate, duration, codec, pixel format and audio presence for one clip."""
    _require_input(src)
    ffprobe = providers.ffprobe_path(ffmpeg)
    if not ffprobe:
        raise ProviderUnavailable("ffprobe not found next to ffmpeg or on PATH")
    args = [
        ffprobe, "-v", "error",
        "-show_entries",
        "stream=codec_type,codec_name,pix_fmt,width,height,r_frame_rate:format=duration,size",
        "-of", "json", str(src),
    ]
    data = json.loads(_run(args, timeout=600) or "{}")
    streams = data.get("streams") or []
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    if not v:
        raise VideoError(f"no video stream in {src}")
    fps = Fraction(v.get("r_frame_rate") or "0/1")
    fmt = data.get("format") or {}
    return {
        "path": str(src),
        "width": int(v["width"]),
        "height": int(v["height"]),
        "fps": round(float(fps), 6) if fps else None,
        "duration": _number(fmt.get("duration")),
        "codec": v.get("codec_name"),
        "pix_fmt": v.get("pix_fmt"),
        "audio": any(s.get("codec_type") == "audio" for s in streams),
        "bytes": int(fmt.get("size") or 0) if str(fmt.get("size") or "").isdigit() else None,
    }


_LOUDNORM_BLOCK = re.compile(r"\{[^{}]*\"input_i\"[^{}]*\}", re.S)


def loudness(ffmpeg: str, src: Path, target: float = -14.0) -> dict:
    """Integrated/loudness-range/true-peak measurement via ffmpeg's loudnorm analysis pass.

    Returns the measured input values and ffmpeg's predicted output values for
    the target. Raises VideoError on a clip with no audio stream.
    """
    meta = info(ffmpeg, src)
    if not meta["audio"]:
        raise VideoError(f"{src}: no audio stream to measure")
    cmd = [
        ffmpeg, "-v", "info", "-i", str(src), "-vn",
        "-af", f"loudnorm=I={target:g}:TP=-1.5:LRA=11:print_format=json",
        "-f", "null", "-",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3600)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise VideoError(f"ffmpeg loudness analysis failed: {exc}") from None
    match = _LOUDNORM_BLOCK.search(proc.stderr or "")
    if not match:
        tail = (proc.stderr or "").strip()[-400:]
        raise VideoError(f"ffmpeg loudness analysis produced no measurement: {tail}" if tail else "ffmpeg loudness analysis produced no measurement")
    raw = json.loads(match.group(0))
    measured = {k: _number(v) for k, v in raw.items() if k != "normalization_type"}
    measured["normalization_type"] = raw.get("normalization_type")
    return {"path": str(src), "target_lufs": target, "measured": measured}


def _even(value: float) -> int:
    return max(2, int(round(value)) // 2 * 2)


def _reframe_filter(w: int, h: int, tw: int, th: int, fit: str) -> str:
    if fit == "crop":
        if w / h > tw / th:
            cw, ch = _even(h * tw / th), h
        else:
            cw, ch = w, _even(w * th / tw)
        x, y = (w - cw) // 2, (h - ch) // 2
        return f"crop={cw}:{ch}:{x}:{y},scale={tw}:{th}:flags=lanczos,setsar=1"
    if fit == "pad":
        if w / h > tw / th:
            sw, sh = tw, _even(tw * h / w)
        else:
            sw, sh = _even(th * w / h), th
        return f"scale={sw}:{sh}:flags=lanczos,pad={tw}:{th}:{(tw - sw) // 2}:{(th - sh) // 2}:black,setsar=1"
    raise VideoError(f"fit must be crop or pad, not {fit!r}")


def _parse_size(size: str) -> tuple[int, int]:
    parts = size.lower().split("x")
    if len(parts) != 2:
        raise VideoError(f"size must look like WxH, not {size!r}")
    try:
        w, h = int(parts[0]), int(parts[1])
    except ValueError:
        raise VideoError(f"size must look like WxH, not {size!r}") from None
    if w <= 0 or h <= 0 or w % 2 or h % 2:
        raise VideoError(f"size {size!r} must be positive even dimensions (yuv420p)")
    return w, h


def _encode(ffmpeg: str, src: Path, out: Path, vf: str, af: str | None, has_audio: bool, crf: int = 18) -> dict:
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [ffmpeg, "-v", "error", "-y", "-i", str(src), "-vf", vf]
    if af and has_audio:
        cmd += ["-af", af]
    cmd += ENCODE + ["-crf", str(crf), "-preset", "medium"]
    cmd += ["-c:a", "aac", "-b:a", "160k"] if has_audio else ["-an"]
    cmd += [str(out)]
    _run(cmd)
    result = info(ffmpeg, out)
    return result


def reframe(ffmpeg: str, src: Path, out: Path, aspect: str, fit: str = "crop", size: str | None = None) -> dict:
    """Crop (default) or pad to an aspect shape, scaled to the canonical size for that shape."""
    meta = info(ffmpeg, src)
    tw, th = _parse_size(size) if size else ASPECT_SIZES.get(aspect, (0, 0))
    if not tw:
        raise VideoError(f"aspect must be one of {sorted(ASPECT_SIZES)}, not {aspect!r}")
    vf = _reframe_filter(meta["width"], meta["height"], tw, th, fit)
    result = _encode(ffmpeg, src, out, vf, None, meta["audio"])
    result.update({"source": meta["path"], "aspect": aspect, "fit": fit, "target_width": tw, "target_height": th})
    return result


def export_platform(ffmpeg: str, src: Path, out: Path, preset: str) -> dict:
    """Finish a clip for a platform: canonical shape (centre-crop) plus loudness normalised to the preset target."""
    spec = PLATFORM_PRESETS.get(preset)
    if not spec:
        raise VideoError(f"preset must be one of {sorted(PLATFORM_PRESETS)}, not {preset!r}")
    meta = info(ffmpeg, src)
    before = None
    af = None
    if meta["audio"]:
        before = loudness(ffmpeg, src, spec["target_lufs"])["measured"]
        af = f"loudnorm=I={spec['target_lufs']:g}:TP=-1.5:LRA=11"
    tw, th = spec["size"]
    vf = _reframe_filter(meta["width"], meta["height"], tw, th, spec["fit"])
    result = _encode(ffmpeg, src, out, vf, af, meta["audio"])
    after = loudness(ffmpeg, out, spec["target_lufs"])["measured"] if meta["audio"] else None
    result.update({
        "source": meta["path"],
        "preset": preset,
        "target_lufs": spec["target_lufs"],
        "loudness_before_input_i": before.get("input_i") if before else None,
        "loudness_after_input_i": after.get("input_i") if after else None,
    })
    return result


def fetch(provider_path: str, url: str, outdir: Path) -> dict:
    """Download source footage with yt-dlp into outdir. The only network command in Video-Forge."""
    outdir.mkdir(parents=True, exist_ok=True)
    template = str(outdir / "%(title).200B [%(id)s].%(ext)s")
    stdout = _run([provider_path, "--print", "after_move:filepath", "-o", template, url], timeout=3600)
    files = [line.strip() for line in stdout.splitlines() if line.strip()]
    return {"url": url, "outdir": str(outdir), "files": files}


def render_project(project: Path, out: Path, quality: str = "standard") -> dict:
    """Render an HTML composition project to MP4 through HyperFrames.

    HyperFrames is an optional detected provider (Node >= 22.19 + FFmpeg +
    headless Chrome on the machine; this forge installs none of it). The
    project's folder is the working directory, so the composition's relative
    assets resolve as its author wrote them. Telemetry is opted out for the
    child unless the user already set HYPERFRAMES_NO_TELEMETRY: a forge
    command should not phone home on someone else's behalf.
    """
    if not project.is_dir():
        raise InputMissing(f"project folder not found: {project}")
    provider = providers.hyperframes_provider()
    if not provider["available"]:
        raise ProviderUnavailable(provider["reason"] or "hyperframes is not available")
    if quality not in ("draft", "standard", "high"):
        raise VideoError(f"quality must be draft, standard or high, not {quality!r}")
    out_abs = out if out.is_absolute() else (Path.cwd() / out)
    out_abs.parent.mkdir(parents=True, exist_ok=True)
    try:
        argv = providers.hyperframes_argv(
            provider["path"], ["render", "--output", str(out_abs), "--quality", quality]
        )
    except ValueError as exc:
        raise VideoError(str(exc)) from None
    env = dict(os.environ)
    env.setdefault("HYPERFRAMES_NO_TELEMETRY", "1")
    try:
        proc = subprocess.run(
            argv, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=3600, cwd=str(project), env=env,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise VideoError(f"hyperframes render did not finish: {exc}") from None
    if proc.returncode != 0:
        tail = "\n".join((proc.stderr or proc.stdout or "").strip().splitlines()[-12:])
        raise VideoError(f"hyperframes render failed (exit {proc.returncode}): {tail}")
    if not out_abs.is_file() or out_abs.stat().st_size == 0:
        raise VideoError(f"hyperframes render produced no output at {out_abs}")
    result = {
        "source": str(project),
        "path": str(out_abs),
        "provider": "hyperframes",
        "version": provider["version"],
        "quality": quality,
        "bytes": out_abs.stat().st_size,
    }
    ffmpeg = providers.ffmpeg_provider()
    if ffmpeg["available"]:
        try:
            meta = info(ffmpeg["path"], out_abs)
            result.update({k: meta[k] for k in ("width", "height", "fps", "duration", "codec", "pix_fmt")})
        except VideoError:
            pass  # the render bytes are the proof; the probe is decoration here
    return result
