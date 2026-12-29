"""Editorial finishing through FFmpeg: probe, loudness, reframe, platform exports,
burned-in captions, thumbnails, and yt-dlp ingest.

Every public function returns a JSON-able dict. Video outputs are H.264 yuv420p
MP4 (or MOV) with +faststart: that plays in browsers and on every platform
player. 4:2:0 needs even dimensions, so every size here is even.

Geometry is computed inside the FFmpeg filtergraph from the decoded frame
(`iw`/`ih` after FFmpeg's autorotation, square pixels after SAR
normalisation), never from ffprobe's stored dimensions: a phone clip stored
1920x1080 with a 90-degree display matrix decodes as 1080x1920, and an
anamorphic clip's stored width is not its displayed width.

Outputs are written to a temporary sibling and moved into place only when the
run succeeded, so a failed encode never leaves a half-written or clobbered file,
and an output path that resolves to the input is refused before FFmpeg runs.

This module deliberately does not do asset-video (seamless loops, exact-length
retimes, timecode strips, frames for atlases) — that stays in AssetForge's
`video` commands, whose outputs feed engines and wallpaper scenes.
"""

from __future__ import annotations

import contextlib
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from fractions import Fraction
from pathlib import Path

from . import providers

X264 = ["-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p", "-preset", "medium"]
DEFAULT_CRF = 18
AUDIO_RATE = 48000
AUDIO_BITRATES = {1: "192k", 2: "384k"}  # YouTube's upload advice for AAC is 128/384/512 kbit/s (mono/stereo/5.1)
AUDIO_BITRATE_SURROUND = "512k"
TRUE_PEAK = -1.5
LRA_TARGET = 11.0
SILENCE_LUFS = -70.0  # loudnorm's absolute gate; at or below it there is nothing to normalise
LUFS_RANGE = (-70.0, -5.0)  # loudnorm's accepted integrated-loudness targets

VIDEO_SUFFIXES = {".mp4": "mp4", ".m4v": "mp4", ".mov": "mov"}
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg")
CAPTION_SUFFIXES = (".srt", ".vtt", ".ass", ".ssa")

ASPECT_SIZES = {"9:16": (1080, 1920), "16:9": (1920, 1080), "1:1": (1080, 1080), "4:5": (1080, 1350)}
FITS = ("crop", "pad", "blur")
PLATFORM_PRESETS = {
    "shorts": {"size": (1080, 1920), "fit": "crop", "target_lufs": -14.0},
    "reels": {"size": (1080, 1920), "fit": "crop", "target_lufs": -14.0},
    "tiktok": {"size": (1080, 1920), "fit": "crop", "target_lufs": -14.0},
    # `tiers`: YouTube serves 1440p to 8K, so a larger source keeps the largest size it can fill
    "youtube": {"size": (1920, 1080), "fit": "crop", "target_lufs": -14.0,
                "tiers": ((7680, 4320), (3840, 2160), (2560, 1440))},
    "instagram-feed": {"size": (1080, 1350), "fit": "crop", "target_lufs": -14.0},
}

HDR_TRANSFERS = {"arib-std-b67": "hlg", "smpte2084": "pq"}

# libass styles for burned-in captions. SRT/VTT are laid out on libass's
# default 384x288 script canvas, so sizes and margins are in those units:
# FontSize 13 is ~87 px tall on a 1920-high frame, ~49 px on 1080.
CAPTION_STYLES = {
    "shorts": {
        "FontName": "Arial", "FontSize": "13", "Bold": "1", "PrimaryColour": "&H00FFFFFF",
        "OutlineColour": "&H00000000", "BorderStyle": "1", "Outline": "2.4", "Shadow": "0",
        "Alignment": "2", "MarginV": "58", "MarginL": "20", "MarginR": "20",
    },
    "classic": {
        "FontName": "Arial", "FontSize": "11", "Bold": "0", "PrimaryColour": "&H00FFFFFF",
        "OutlineColour": "&H00000000", "BorderStyle": "1", "Outline": "1.6", "Shadow": "0.6",
        "Alignment": "2", "MarginV": "18", "MarginL": "16", "MarginR": "16",
    },
    "boxed": {
        "FontName": "Arial", "FontSize": "11", "Bold": "1", "PrimaryColour": "&H00FFFFFF",
        "BackColour": "&H99000000", "OutlineColour": "&H99000000", "BorderStyle": "3", "Outline": "1.2",
        "Shadow": "0", "Alignment": "2", "MarginV": "24", "MarginL": "16", "MarginR": "16",
    },
}

_PROBE_ENTRIES = (
    "stream=index,codec_type,codec_name,pix_fmt,width,height,sample_aspect_ratio,color_transfer,color_space,color_range,duration,r_frame_rate,"
    "avg_frame_rate,sample_rate,channels,bit_rate:stream_disposition=attached_pic:"
    "stream_side_data=rotation:stream_tags=rotate:format=duration,size,bit_rate,format_name"
)


class VideoError(RuntimeError):
    """A run failure (exit 6): FFmpeg/yt-dlp failed, or the input has no usable stream."""

    code = 6
    kind = "run_failed"

    def __init__(self, message: str, hint: str | None = None) -> None:
        super().__init__(message)
        self.hint = hint


class ProviderUnavailable(VideoError):
    code = 4
    kind = "provider_unavailable"


class InputMissing(VideoError):
    code = 3
    kind = "input_missing"


class UsageError(VideoError):
    code = 2
    kind = "usage"


# ---------------------------------------------------------------- helpers


def _tail(text: str, lines: int = 12, chars: int = 1500) -> str:
    """The last lines of a tool's stderr: the error is at the end, the banner is noise."""
    kept = "\n".join(line for line in (text or "").strip().splitlines()[-lines:])
    return kept[-chars:]


def _run_proc(cmd: list[str], timeout: float = 3600, cwd: str | None = None) -> subprocess.CompletedProcess:
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=timeout, cwd=cwd, stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired:
        raise VideoError(f"{Path(cmd[0]).name} did not finish within {timeout:g} s") from None
    except OSError as exc:
        raise VideoError(f"cannot run {cmd[0]}: {exc}") from None
    if proc.returncode != 0:
        tail = _tail(proc.stderr) or f"exit code {proc.returncode}, no message"
        raise VideoError(f"{Path(cmd[0]).name} failed: {tail}")
    return proc


def _run(cmd: list[str], timeout: float = 3600, cwd: str | None = None) -> str:
    return _run_proc(cmd, timeout, cwd).stdout


def _number(value) -> float | None:
    """A finite float or None: JSON has no Infinity/NaN, and loudnorm prints -inf for silence."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _int(value) -> int | None:
    text = str(value if value is not None else "")
    return int(text) if text.isdigit() else None


def _ratio(value) -> Fraction | None:
    """'30000/1001' or '4:3' as a positive Fraction; '0/0', 'N/A' and garbage are None."""
    num, sep, den = str(value or "").replace(":", "/").partition("/")
    try:
        ratio = Fraction(int(num), int(den) if sep else 1)
    except (ValueError, ZeroDivisionError):
        return None
    return ratio if ratio > 0 else None


def _arg(path: Path) -> str:
    """Absolute path for an argv slot: a relative name starting with '-' would read as an option."""
    return os.path.abspath(path)


def _require_input(src: Path) -> None:
    if not src.is_file():
        raise InputMissing(f"input not found: {src}")


def _same_file(a: Path, b: Path) -> bool:
    with contextlib.suppress(OSError):
        if a.exists() and b.exists():
            return os.path.samefile(a, b)
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def make_folder(path: Path) -> None:
    """Create a folder for output; a file in the way is the caller's mistake, not a crash."""
    try:
        path.mkdir(parents=True, exist_ok=True)
    except (FileExistsError, NotADirectoryError):
        raise UsageError(f"cannot create the folder {path}: a file is in the way") from None


def output_path(out: Path) -> Path:
    """An output file's absolute path, its folder created."""
    out_abs = Path(os.path.abspath(out))
    if out_abs.is_dir():
        raise UsageError(f"{out} is a folder; name the file to write")
    make_folder(out_abs.parent)
    return out_abs


def _output(src: Path, out: Path, suffixes, what: str) -> Path:
    """Validate an output path and return it absolute (parent created)."""
    if out.suffix.lower() not in suffixes:
        raise UsageError(f"{what} must end in {', '.join(suffixes)}, not {out.name!r}")
    if _same_file(src, out):
        raise UsageError(f"output {out} is the input file; choose another path (the source would be destroyed)")
    return output_path(out)


@contextlib.contextmanager
def _atomic(out_abs: Path) -> Iterator[Path]:
    """Yield a temporary sibling (same suffix) that replaces out_abs only if the block succeeds."""
    tmp = out_abs.with_name(f".{out_abs.stem}.vf{os.getpid()}.tmp{out_abs.suffix}")
    try:
        yield tmp
        if not tmp.is_file() or tmp.stat().st_size == 0:
            raise VideoError(f"the run produced no output at {out_abs}")
        os.replace(tmp, out_abs)
    finally:
        tmp.unlink(missing_ok=True)


def write_text_atomic(path: Path, text: str) -> None:
    make_folder(path.parent)
    tmp = path.with_name(f".{path.name}.vf{os.getpid()}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def parse_time(text: str | float | None) -> float | None:
    """Seconds from '12.5', '1:05' or '0:01:05.250'; None stays None."""
    if text is None:
        return None
    parts = str(text).strip().split(":")
    try:
        nums = [float(p) for p in parts]
    except ValueError:
        raise UsageError(f"time must be seconds or [hh:]mm:ss[.ms], not {text!r}") from None
    if len(nums) > 3 or any(n < 0 or not math.isfinite(n) for n in nums) or any(n >= 60 for n in nums[1:]):
        raise UsageError(f"time must be seconds or [hh:]mm:ss[.ms], not {text!r}")
    seconds = 0.0
    for n in nums:
        seconds = seconds * 60 + n
    return seconds


def parse_focus(text: str | None) -> tuple[float, float]:
    """Crop position 'X' or 'X,Y' in 0..1 (0 = left/top, 0.5 = centre, 1 = right/bottom)."""
    if not text:
        return 0.5, 0.5
    try:
        values = [float(v) for v in str(text).split(",")]
    except ValueError:
        values = []
    if not 1 <= len(values) <= 2 or any(not 0.0 <= v <= 1.0 for v in values):
        raise UsageError(f"focus must be X or X,Y with values from 0 to 1, not {text!r}")
    return values[0], values[1] if len(values) == 2 else 0.5


def _parse_size(size: str) -> tuple[int, int]:
    parts = size.lower().split("x")
    if len(parts) != 2:
        raise UsageError(f"size must look like WxH, not {size!r}")
    try:
        w, h = int(parts[0]), int(parts[1])
    except ValueError:
        raise UsageError(f"size must look like WxH, not {size!r}") from None
    if w <= 0 or h <= 0 or w % 2 or h % 2:
        raise UsageError(f"size {size!r} must be positive even dimensions (yuv420p)")
    return w, h


def _check_lufs(target: float) -> None:
    lo, hi = LUFS_RANGE
    if not lo <= target <= hi:
        raise UsageError(f"loudness target must be between {lo:g} and {hi:g} LUFS, not {target:g}")


def _even(value: float) -> int:
    return max(2, int(round(value)) // 2 * 2)


_FILTERS: dict[str, set[str]] = {}


def has_filter(ffmpeg: str, name: str) -> bool:
    """Whether this FFmpeg build has a filter (cached per binary; one `-filters` run)."""
    if ffmpeg not in _FILTERS:
        try:
            listing = _run([ffmpeg, "-hide_banner", "-nostdin", "-filters"], timeout=60)
        except VideoError:
            listing = ""
        _FILTERS[ffmpeg] = {parts[1] for parts in (line.split() for line in listing.splitlines()) if len(parts) > 2}
    return name in _FILTERS[ffmpeg]


# ---------------------------------------------------------------- probe


def info(ffmpeg: str, src: Path) -> dict:
    """Size, frame rate, duration, codecs, pixel format, rotation, SAR and audio facts for one clip.

    `width`/`height` are the stored stream dimensions; `display_width`/
    `display_height` are what a player shows (SAR applied, rotation applied).
    An audio-only file reports `video: false` with null picture fields.
    """
    _require_input(src)
    ffprobe = providers.ffprobe_path(ffmpeg)
    if not ffprobe:
        raise ProviderUnavailable("ffprobe not found next to ffmpeg or on PATH (or set FFPROBE_EXE)",
                                  hint=providers.FFMPEG_HINT)
    out = _run([ffprobe, "-v", "error", "-show_entries", _PROBE_ENTRIES, "-of", "json", _arg(src)], timeout=600)
    try:
        data = json.loads(out or "{}")
    except ValueError:
        raise VideoError(f"ffprobe printed no readable JSON for {src}") from None
    streams = data.get("streams") or []
    v = next((s for s in streams if s.get("codec_type") == "video"
              and not (s.get("disposition") or {}).get("attached_pic")), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if v is None and a is None:
        raise VideoError(f"no video or audio stream in {src}")
    fmt = data.get("format") or {}
    result: dict = {
        "path": str(src),
        "width": None, "height": None, "fps": None,
        "duration": _number(fmt.get("duration")),
        "codec": None, "pix_fmt": None,
        "audio": a is not None,
        "bytes": _int(fmt.get("size")),
        "video": v is not None,
        "display_width": None, "display_height": None,
        "rotation": 0, "sar": None, "avg_fps": None,
        "bit_rate": _int(fmt.get("bit_rate")),
        "format": fmt.get("format_name"),
        "video_stream": v.get("index") if v else None,
        "audio_stream": a.get("index") if a else None,
        "audio_codec": a.get("codec_name") if a else None,
        "sample_rate": _int(a.get("sample_rate")) if a else None,
        "channels": a.get("channels") if a else None,
        "hdr": HDR_TRANSFERS.get(v.get("color_transfer")) if v else None,
        "video_duration": _number(v.get("duration")) if v else None,
        "audio_duration": _number(a.get("duration")) if a else None,
    }
    if v is not None:
        width, height = _int(v.get("width")), _int(v.get("height"))
        if not width or not height:
            raise VideoError(f"{src}: video stream {v.get('index')} reports no picture size")
        fps, avg = _ratio(v.get("r_frame_rate")), _ratio(v.get("avg_frame_rate"))
        sar = _ratio(v.get("sample_aspect_ratio")) or Fraction(1)
        rotation = 0
        for side in v.get("side_data_list") or []:
            if isinstance(side, dict) and _number(side.get("rotation")) is not None:
                rotation = int(round(float(side["rotation"])))
        if not rotation:
            rotation = int(_number((v.get("tags") or {}).get("rotate")) or 0)
        rotation %= 360
        disp_w, disp_h = _even(width * sar), height
        if rotation in (90, 270):
            disp_w, disp_h = disp_h, disp_w
        result.update({
            "width": width, "height": height,
            "fps": round(float(fps), 6) if fps else None,
            "codec": v.get("codec_name"), "pix_fmt": v.get("pix_fmt"),
            "color_space": v.get("color_space"), "color_range": v.get("color_range"),
            "display_width": disp_w, "display_height": disp_h,
            "rotation": rotation, "sar": f"{sar.numerator}:{sar.denominator}",
            "avg_fps": round(float(avg), 6) if avg else None,
        })
    return result


def _require_video(meta: dict) -> None:
    if not meta.get("video"):
        raise VideoError(f"no video stream in {meta['path']} (audio-only input)")


# ---------------------------------------------------------------- loudness


_LOUDNORM_BLOCK = re.compile(r"\{[^{}]*\"input_i\"[^{}]*\}", re.S)


def _parse_loudnorm(stderr: str) -> dict | None:
    blocks = _LOUDNORM_BLOCK.findall(stderr or "")
    if not blocks:
        return None
    try:
        raw = json.loads(blocks[-1])
    except ValueError:
        return None
    measured = {k: _number(v) for k, v in raw.items() if k != "normalization_type"}
    measured["normalization_type"] = raw.get("normalization_type")
    return measured


def _trim(meta: dict, start: float | None, end: float | None) -> tuple[list[str], list[str], dict | None]:
    """(-ss before -i, -t after -i, report) for an optional [start, end) window in seconds."""
    if start is None and end is None:
        return [], [], None
    s = start or 0.0
    duration = meta.get("duration")
    if end is not None and end <= s:
        raise UsageError(f"--end ({end:g} s) must be after --start ({s:g} s)")
    if duration and s >= duration:
        raise UsageError(f"--start ({s:g} s) is at or past the end of the clip ({duration:g} s)")
    if duration and end is not None:
        end = min(end, duration)
    pre = ["-ss", f"{s:.3f}"] if s else []
    post = ["-t", f"{end - s:.3f}"] if end is not None else []
    return pre, post, {"start": s, "end": end}


def _is_silent(measured: dict | None) -> bool:
    value = (measured or {}).get("input_i")
    return value is None or value <= SILENCE_LUFS


def loudness(ffmpeg: str, src: Path, target: float = -14.0, start: float | None = None,
             end: float | None = None, meta: dict | None = None) -> dict:
    """Integrated loudness, loudness range and true peak via FFmpeg's loudnorm analysis pass.

    Returns the measured input values and loudnorm's predicted output for the
    target. Silence (no measurable loudness) reports null values and
    `silent: true` instead of the -inf FFmpeg prints. Works on audio-only files.
    """
    _check_lufs(target)
    meta = meta or info(ffmpeg, src)
    if not meta["audio"]:
        raise VideoError(f"{src}: no audio stream to measure")
    pre, post, window = _trim(meta, start, end)
    cmd = [
        ffmpeg, "-hide_banner", "-nostdin", "-nostats", "-v", "info", *pre, "-i", _arg(src), *post,
        "-map", f"0:{meta['audio_stream']}", "-vn", "-sn", "-dn",
        "-af", f"loudnorm=I={target:g}:TP={TRUE_PEAK:g}:LRA={LRA_TARGET:g}:print_format=json",
        "-f", "null", "-",
    ]
    proc = _run_proc(cmd)
    measured = _parse_loudnorm(proc.stderr)
    if measured is None:
        tail = _tail(proc.stderr)
        raise VideoError(f"ffmpeg loudness analysis produced no measurement: {tail}" if tail
                         else "ffmpeg loudness analysis produced no measurement")
    result = {"path": str(src), "target_lufs": target, "measured": measured, "silent": _is_silent(measured)}
    if window:
        result["trim"] = window
    return result


def _loudnorm_two_pass(target: float, m: dict) -> tuple[str, float]:
    """Second-pass loudnorm from a first-pass measurement: linear gain when it fits under the
    true-peak ceiling (FFmpeg falls back to dynamic on its own when it does not). The LRA
    target is raised to cover the measured range so a wide-range mix stays linear."""
    lra = max(LRA_TARGET, min(50.0, math.ceil((m.get("input_lra") or 0.0) + 1.0)))
    values = (m.get("input_i"), m.get("input_tp"), m.get("input_lra"), m.get("input_thresh"), m.get("target_offset"))
    if any(v is None for v in values):
        return f"loudnorm=I={target:g}:TP={TRUE_PEAK:g}:LRA={lra:g}:print_format=json", lra
    i, tp, lra_in, thresh, offset = values
    return (
        f"loudnorm=I={target:g}:TP={TRUE_PEAK:g}:LRA={lra:g}:measured_I={i:.2f}:measured_TP={tp:.2f}"
        f":measured_LRA={lra_in:.2f}:measured_thresh={thresh:.2f}:offset={offset:.2f}:linear=true"
        f":print_format=json"
    ), lra


# ---------------------------------------------------------------- filters


def shape_filter(tw: int, th: int, fit: str, focus: tuple[float, float] = (0.5, 0.5), sar_fix: bool = False) -> str:
    """Filtergraph that turns any decoded frame into exactly tw x th.

    crop: fill the frame, cut the overflow at `focus` (0..1 per axis).
    pad:  fit inside, black bars.
    blur: fit inside over a blurred, slightly darkened fill of the same shot.
    Expressions use the decoded frame (`iw`/`ih`), so autorotated phone
    footage is shaped by what is displayed; `sar_fix` first resamples
    anamorphic pixels to square.
    """
    pre = "scale=trunc(iw*sar/2)*2:ih:flags=lanczos,setsar=1," if sar_fix else ""
    if fit == "crop":
        fx, fy = focus
        return (
            pre + f"crop=w='min(iw,trunc(ih*{tw}/{th}/2)*2)':h='min(ih,trunc(iw*{th}/{tw}/2)*2)'"
            f":x='(iw-ow)*{fx:g}':y='(ih-oh)*{fy:g}',scale={tw}:{th}:flags=lanczos,setsar=1"
        )
    fitted = f"scale={tw}:{th}:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos"
    if fit == "pad":
        return pre + f"{fitted},pad={tw}:{th}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1"
    if fit == "blur":
        return (
            pre + f"split=2[vfbg][vffg];"
            f"[vfbg]scale={tw}:{th}:force_original_aspect_ratio=increase:flags=bilinear,crop={tw}:{th},"
            f"boxblur=luma_radius='min(w,h)/20':luma_power=2:chroma_radius='min(cw,ch)/20':chroma_power=2,"
            f"eq=brightness=-0.06[vfbgb];"
            f"[vffg]{fitted}[vffgs];[vfbgb][vffgs]overlay=x=(W-w)/2:y=(H-h)/2,setsar=1"
        )
    raise UsageError(f"fit must be one of {', '.join(FITS)}, not {fit!r}")


def sdr_filter(ffmpeg: str, meta: dict) -> str | None:
    """HDR (HLG from phones, PQ) to BT.709 SDR; None for an SDR source.

    Every output here is 8-bit 4:2:0 H.264, which players show as SDR: HDR code values written into it
    unconverted look grey and flat. 203 nits is SDR white (ITU-R BT.2408). The curve is the identity up to
    half of it, so skin and mid-tones keep their level, and rolls highlights off up to 1000 nits.
    """
    if not meta.get("hdr"):
        return None
    if not (has_filter(ffmpeg, "zscale") and has_filter(ffmpeg, "tonemap")):
        raise ProviderUnavailable("this clip is HDR and this FFmpeg build has no `zscale`/`tonemap` filter for it",
                                  hint="use a full FFmpeg build (winget install Gyan.FFmpeg) or set FFMPEG_EXE")
    transfer = {name: key for key, name in HDR_TRANSFERS.items()}[meta["hdr"]]
    return (f"zscale=tin={transfer}:pin=bt2020:min=bt2020nc:t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,"
            "tonemap=mobius:param=0.5:peak=4.93:desat=0,zscale=t=bt709:m=bt709:p=bt709:r=tv,format=yuv420p")


BT709 = "setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv"


def bt709_filter(meta: dict) -> str | None:
    """The step that turns any other SDR source into BT.709 limited range, before anything else touches it;
    None for footage that already is. FFmpeg converts RGB, GIF and screen recordings with the BT.601 matrix
    when nobody names one, and players and YouTube read an untagged H.264 file as BT.709: red shifts to orange.
    """
    pix = str(meta.get("pix_fmt") or "")
    space, full = meta.get("color_space"), meta.get("color_range") == "pc" or pix.startswith("yuvj")
    known = space not in (None, "", "unknown", "unspecified", "reserved")
    rgb = pix.startswith(("rgb", "bgr", "gbr", "argb", "abgr", "0rgb", "pal", "x2")) or space in ("gbr", "rgb")
    if not rgb and not known:       # untagged video: the matrix its size was made with
        space = "bt709" if min(meta.get("width") or 0, meta.get("height") or 0) >= 720 else "smpte170m"
    if not rgb and space == "bt709" and not full:
        return None
    guess = "" if rgb or known else f"setparams=colorspace={space},"
    chroma = "yuv444p" if rgb or "444" in pix else "yuv420p"
    return f"{guess}scale=out_color_matrix=bt709:out_range=tv,format={chroma},{BT709}"


def _preset_size(meta: dict, spec: dict, fit: str) -> tuple[int, int]:
    """The preset's size, or the largest of its `tiers` this source fills without being enlarged."""
    w, h = meta["display_width"], meta["display_height"]
    for tw, th in spec.get("tiers", ()):
        scales = (w / tw, h / th)
        if (min(scales) if fit == "crop" else max(scales)) >= 1:
            return tw, th
    return spec["size"]


def _needs_sar_fix(meta: dict) -> bool:
    sar = _ratio(meta.get("sar"))
    return bool(sar) and sar != 1


def _subtitles_filter(name: str, style: str | None, font_size: float | None) -> str:
    """libass burn-in of a caption file that sits in the run's working directory as `name`
    (no drive letters or spaces reach the filtergraph, so no escaping is needed)."""
    if name.endswith((".ass", ".ssa")) and style is None and font_size is None:
        return f"subtitles=filename={name}"  # an ASS file carries its own styling
    spec = dict(CAPTION_STYLES[style or "shorts"])
    if font_size is not None:
        spec["FontSize"] = f"{font_size:g}"
    force = ",".join(f"{k}={v}" for k, v in spec.items())
    return f"subtitles=filename={name}:force_style='{force}'"


# ---------------------------------------------------------------- encode


def _encode(ffmpeg: str, src: Path, out_abs: Path, meta: dict, vf: str, *, af: str | None = None,
            trim: tuple[list[str], list[str]] = ([], []), crf: int = DEFAULT_CRF,
            captions: Path | None = None, style: str | None = None, font_size: float | None = None,
            copy_audio: bool = False) -> str:
    """One H.264 encode of the first real video stream (+ first audio stream). Returns FFmpeg's stderr."""
    if captions is not None and not has_filter(ffmpeg, "subtitles"):
        raise ProviderUnavailable("this FFmpeg build has no libass `subtitles` filter, needed to burn captions",
                                  hint="use a full FFmpeg build (winget install Gyan.FFmpeg) or set FFMPEG_EXE")
    pre, post = trim
    offset = _seek_seconds(pre)
    if tone := sdr_filter(ffmpeg, meta) or bt709_filter(meta):
        vf = f"{tone},{vf}"
    vf = f"{vf},{BT709}"
    # A stuck FFmpeg must end some day; a slow one must not: 4K on an old PC runs at a tenth of real time.
    limit = max(3600.0, 120.0 * float(meta.get("duration") or 0))
    with contextlib.ExitStack() as stack:
        cwd = burn_in = None
        if captions is not None:
            work = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="videoforge-burn-")))
            name = "captions" + captions.suffix.lower()
            shutil.copyfile(captions, work / name)
            burn_in = _subtitles_filter(name, style, font_size)
            cwd = str(work)
        tmp = stack.enter_context(_atomic(out_abs))

        def command(input_seek: bool) -> list[str]:
            chain = vf
            if burn_in:
                if offset and input_seek:
                    # `-ss` before `-i` restarts the clock at 0; cue times are source times, so
                    # libass sees source timestamps and the output clock is restored after it
                    chain += f",setpts=PTS+{offset:.3f}/TB,{burn_in},setpts=PTS-STARTPTS"
                else:  # an output-side `-ss` trims after the filters: they already see source time
                    chain += f",{burn_in}"
            seek_in, seek_out = (pre, []) if input_seek else ([], pre)
            cmd = [
                ffmpeg, "-hide_banner", "-nostdin", "-nostats", "-v", "info" if af else "error", "-y",
                *seek_in, "-i", _arg(src), *seek_out, *post, "-map", f"0:{meta['video_stream']}",
            ]
            if meta["audio"]:
                cmd += ["-map", f"0:{meta['audio_stream']}"]
            cmd += ["-sn", "-dn", "-vf", chain]
            if meta["audio"]:
                if af:
                    cmd += ["-af", af]
                if copy_audio and not af:
                    cmd += ["-c:a", "copy"]
                else:
                    cmd += ["-c:a", "aac", "-b:a", AUDIO_BITRATES.get(meta["channels"], AUDIO_BITRATE_SURROUND)]
            else:
                cmd += ["-an"]
            return [*cmd, *X264, "-crf", str(crf), "-movflags", "+faststart",
                    "-f", VIDEO_SUFFIXES[out_abs.suffix.lower()], str(tmp)]

        stderr = _run_proc(command(True), limit, cwd).stderr
        if not _has_video(ffmpeg, tmp):
            if not offset:
                raise VideoError("FFmpeg wrote no video frames for this clip",
                                 hint="check the source with `videoforge info`; it may be damaged")
            # Input seeking on streams without a usable index (MPEG-TS with sparse keyframes) can
            # land past the only keyframe and decode nothing; seeking after decode is exact.
            stderr = _run_proc(command(False), limit, cwd).stderr
            if not _has_video(ffmpeg, tmp):
                raise VideoError(f"FFmpeg wrote no video frames after --start {offset:g}",
                                 hint="the source may be damaged near that point; try another --start")
        return stderr


def _has_video(ffmpeg: str, path: Path) -> bool:
    """True when the encode wrote a video stream (FFmpeg exits 0 when a seek decodes nothing)."""
    if not path.is_file() or path.stat().st_size == 0:
        return False
    ffprobe = providers.ffprobe_path(ffmpeg)
    if not ffprobe:
        raise ProviderUnavailable("ffprobe not found next to ffmpeg or on PATH (or set FFPROBE_EXE)",
                                  hint=providers.FFMPEG_HINT)
    out = _run([ffprobe, "-v", "error", "-select_streams", "v", "-show_entries", "stream=codec_type",
                "-of", "csv=p=0", str(path)], timeout=600)
    return "video" in out


def _seek_seconds(pre: list[str]) -> float:
    return float(pre[pre.index("-ss") + 1]) if "-ss" in pre else 0.0


def _caption_input(captions: Path | None) -> Path | None:
    if captions is None:
        return None
    _require_input(captions)
    if captions.suffix.lower() not in CAPTION_SUFFIXES:
        raise UsageError(f"captions must be {', '.join(CAPTION_SUFFIXES)}, not {captions.name!r}")
    return captions


def _check_crf(crf: int) -> int:
    if not 0 <= crf <= 51:
        raise UsageError(f"crf must be 0-51 (lower is better quality; default {DEFAULT_CRF}), not {crf}")
    return crf


def reframe(ffmpeg: str, src: Path, out: Path, aspect: str, fit: str = "crop", size: str | None = None, *,
            start: float | None = None, end: float | None = None, focus: str | None = None,
            crf: int = DEFAULT_CRF, captions: Path | None = None, style: str | None = None,
            font_size: float | None = None) -> dict:
    """Crop (default), pad or blur-fill to an aspect shape at its canonical size (or an even WxH)."""
    if size:
        tw, th = _parse_size(size)
    elif aspect in ASPECT_SIZES:
        tw, th = ASPECT_SIZES[aspect]
    else:
        raise UsageError(f"aspect must be one of {sorted(ASPECT_SIZES)}, not {aspect!r}")
    focus_xy = parse_focus(focus)
    _check_crf(crf)
    captions = _caption_input(captions)
    meta = info(ffmpeg, src)
    _require_video(meta)
    out_abs = _output(src, out, VIDEO_SUFFIXES, "output")
    pre, post, window = _trim(meta, start, end)
    vf = shape_filter(tw, th, fit, focus_xy, _needs_sar_fix(meta))
    _encode(ffmpeg, src, out_abs, meta, vf, trim=(pre, post), crf=crf, captions=captions, style=style,
            font_size=font_size)
    result = info(ffmpeg, out_abs)
    result.update({
        "source": meta["path"], "source_hdr": meta["hdr"], "aspect": aspect, "fit": fit,
        "target_width": tw, "target_height": th,
        "focus": list(focus_xy), "trim": window, "captions": str(captions) if captions else None,
    })
    return result


def export_platform(ffmpeg: str, src: Path, out: Path, preset: str, *, start: float | None = None,
                    end: float | None = None, fit: str | None = None, focus: str | None = None,
                    lufs: float | None = None, crf: int = DEFAULT_CRF, captions: Path | None = None,
                    style: str | None = None, font_size: float | None = None, size: str | None = None) -> dict:
    """Finish a clip for a platform: canonical shape plus two-pass loudness normalisation.

    The first loudnorm pass is the `before` measurement (which the report
    needs anyway); the encode reuses it for linear gain, so the mix is moved,
    not compressed, whenever the true-peak ceiling allows. The output is
    measured again and both numbers are reported.
    """
    spec = PLATFORM_PRESETS.get(preset)
    if not spec:
        raise UsageError(f"preset must be one of {sorted(PLATFORM_PRESETS)}, not {preset!r}")
    target = spec["target_lufs"] if lufs is None else lufs
    _check_lufs(target)
    _check_crf(crf)
    fit = fit or spec["fit"]
    chosen = _parse_size(size) if size else None
    focus_xy = parse_focus(focus)
    captions = _caption_input(captions)
    meta = info(ffmpeg, src)
    _require_video(meta)
    out_abs = _output(src, out, VIDEO_SUFFIXES, "output")
    pre, post, window = _trim(meta, start, end)
    warnings: list[str] = []
    before = after = None
    af = None
    normalization = "none"
    lra = None
    if meta["audio"]:
        before = loudness(ffmpeg, src, target, start, end, meta=meta)["measured"]
        if _is_silent(before):
            warnings.append("audio is silent (at or below the -70 LUFS gate); loudness left unchanged")
        else:
            loudnorm, lra = _loudnorm_two_pass(target, before)
            af = f"{loudnorm},aresample={AUDIO_RATE}"
        if af is None:
            af = f"aresample={AUDIO_RATE}"  # platform delivery is 48 kHz even when the level is left alone
    tw, th = chosen or _preset_size(meta, spec, fit)
    vf = shape_filter(tw, th, fit, focus_xy, _needs_sar_fix(meta))
    stderr = _encode(ffmpeg, src, out_abs, meta, vf, af=af, trim=(pre, post), crf=crf, captions=captions,
                     style=style, font_size=font_size)
    if lra is not None:
        second = _parse_loudnorm(stderr)
        normalization = (second or {}).get("normalization_type") or "unknown"
    result = info(ffmpeg, out_abs)
    if meta["audio"]:
        after = loudness(ffmpeg, out_abs, target, meta=result)["measured"]
        if lra is not None and after.get("input_i") is not None and abs(after["input_i"] - target) > 1.0:
            warnings.append(f"output loudness {after['input_i']:g} LUFS is more than 1 LU from the {target:g} target")
    result.update({
        "source": meta["path"],
        "source_hdr": meta["hdr"],
        "preset": preset,
        "target_lufs": target,
        "loudness_before_input_i": before.get("input_i") if before else None,
        "loudness_after_input_i": after.get("input_i") if after else None,
        "loudness_after_true_peak": after.get("input_tp") if after else None,
        "normalization": normalization,
        "lra_target": lra,
        "fit": fit,
        "focus": list(focus_xy),
        "trim": window,
        "captions": str(captions) if captions else None,
        "warnings": warnings,
    })
    return result


def burn(ffmpeg: str, src: Path, captions: Path, out: Path, *, style: str | None = None,
         font_size: float | None = None, crf: int = DEFAULT_CRF) -> dict:
    """Burn a caption file (SRT/VTT/ASS) into the picture at the clip's own size; audio is copied."""
    _check_crf(crf)
    captions = _caption_input(captions)
    meta = info(ffmpeg, src)
    _require_video(meta)
    out_abs = _output(src, out, VIDEO_SUFFIXES, "output")
    if _same_file(captions, out_abs):
        raise UsageError("output is the caption file; choose another path")
    pre = "scale=trunc(iw*sar/2)*2:ih:flags=lanczos,setsar=1," if _needs_sar_fix(meta) else ""
    vf = pre + "scale=trunc(iw/2)*2:trunc(ih/2)*2,setsar=1"
    _encode(ffmpeg, src, out_abs, meta, vf, crf=crf, captions=captions, style=style, font_size=font_size,
            copy_audio=meta.get("audio_codec") == "aac")
    result = info(ffmpeg, out_abs)
    result.update({"source": meta["path"], "source_hdr": meta["hdr"], "captions": str(captions), "style": style or (
        "file" if captions.suffix.lower() in (".ass", ".ssa") and font_size is None else "shorts")})
    return result


def thumbnail(ffmpeg: str, src: Path, out: Path, *, at: float | None = None, size: str | None = None) -> dict:
    """One still for a platform thumbnail or poster: the frame at `at` seconds, or else the most
    representative frame of a short window a quarter of the way in (FFmpeg `thumbnail`)."""
    meta = info(ffmpeg, src)
    _require_video(meta)
    out_abs = _output(src, out, IMAGE_SUFFIXES, "thumbnail")
    duration = meta.get("duration") or 0.0
    if at is not None and duration and at >= duration:
        raise UsageError(f"--at ({at:g} s) is at or past the end of the clip ({duration:g} s)")
    seek = at if at is not None else round(duration * 0.25, 3)
    filters = ["scale=trunc(iw*sar/2)*2:ih:flags=lanczos,setsar=1"] if _needs_sar_fix(meta) else []
    if at is None:
        filters.append("thumbnail=n=60")
    if tone := sdr_filter(ffmpeg, meta):
        filters.append(tone)
    if size:
        tw, th = _parse_size(size)
        filters.append(shape_filter(tw, th, "crop"))
    seek_args = ["-ss", f"{seek:.3f}"] if seek else []

    def command(input_seek: bool, tmp: Path) -> list[str]:
        cmd = [ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y", *(seek_args if input_seek else []),
               "-i", _arg(src), *([] if input_seek else seek_args),
               "-map", f"0:{meta['video_stream']}", "-an", "-sn", "-dn"]
        if filters:
            cmd += ["-vf", ",".join(filters)]
        cmd += ["-frames:v", "1", "-update", "1"]
        if out_abs.suffix.lower() in (".jpg", ".jpeg"):
            cmd += ["-q:v", "2"]
        return [*cmd, str(tmp)]

    with _atomic(out_abs) as tmp:
        _run(command(True, tmp))
        if seek_args and (not tmp.is_file() or tmp.stat().st_size == 0):
            _run(command(False, tmp))  # input seek decoded nothing (sparse-keyframe TS): seek after decode
    probe = info(ffmpeg, out_abs)
    return {
        "source": meta["path"], "path": str(out_abs), "width": probe["width"], "height": probe["height"],
        "at": seek, "method": "timed" if at is not None else "representative", "bytes": out_abs.stat().st_size,
    }


# ---------------------------------------------------------------- ingest / render


_URL = re.compile(r"^https?://[^\s]+$", re.I)


def fetch(provider_path: str, url: str, outdir: Path, *, playlist: bool = False, max_height: int | None = None,
          ffmpeg: str | None = None) -> dict:
    """Download source footage with yt-dlp into outdir. The only network command in Video-Forge.

    Only http(s) URLs are accepted and the URL is passed after `--`, so it can
    never be read as a yt-dlp option. A playlist URL downloads one video unless
    `playlist` is set. The resolved FFmpeg is handed to yt-dlp for merging
    (FFMPEG_EXE stays a decision there too), and each file is probed.
    """
    if not _URL.match(url or ""):
        raise UsageError(f"url must be an http(s) URL, not {url!r}")
    if max_height is not None and max_height <= 0:
        raise UsageError(f"max height must be a positive number of pixels, not {max_height}")
    outdir = Path(os.path.abspath(outdir))
    make_folder(outdir)
    # yt-dlp answers a pipe in the console's code page: a title with ?, accents or emoji came back as a path
    # that does not exist. Its YouTube reader needs a JavaScript runtime and only looks for Deno by itself.
    template = str(outdir / "%(title).200B [%(id)s].%(ext)s")
    cmd = [provider_path, "--yes-playlist" if playlist else "--no-playlist",
           "--encoding", "utf-8", "--print", "after_move:filepath", "-o", template]
    node = providers.node_provider()
    major = re.match(r"v?(\d+)", str(node.get("version") or ""))
    if (node.get("path") and major and int(major[1]) >= 22
            and "--js-runtimes" in _run([provider_path, "--help"], timeout=120)):
        cmd += ["--js-runtimes", f"node:{node['path']}"]
    if ffmpeg:
        cmd += ["--ffmpeg-location", ffmpeg]
    if max_height:
        cmd += ["-f", f"bv*[height<={max_height}]+ba/b[height<={max_height}]"]
    proc = _run_proc([*cmd, "--", url], timeout=6 * 3600)
    files = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    warnings = [line.strip() for line in proc.stderr.splitlines() if line.startswith("WARNING")][:10]
    missing = [name for name in files if not Path(name).is_file()]
    if files and len(missing) == len(files):
        raise VideoError(f"yt-dlp finished, but the file it names is not there: {missing[0]}", hint=f"look in {outdir}")
    warnings += [f"yt-dlp named a file that is not there: {name}" for name in missing]
    media = []
    if ffmpeg:
        for name in files:
            if name in missing:
                continue
            try:
                probe = info(ffmpeg, Path(name))
            except VideoError as exc:
                warnings.append(f"{Path(name).name} could not be read: {exc}")
                continue
            keys = ("path", "width", "height", "fps", "duration", "codec", "audio", "bytes")
            media.append({k: probe[k] for k in keys})
    result = {"url": url, "outdir": str(outdir), "files": files, "media": media, "playlist": playlist}
    if warnings:
        result["warnings"] = warnings
    return result
