"""What a clip does over time, in numbers: for agents that see single frames, or none.

A model that looks at stills cannot see a freeze, a stutter, a flash of black, a cut or missing
sound. One low-resolution decode measures every frame (mean luma, brightest pixel, change from the
frame before, scene score); one audio pass measures loudness, peak and silence. Findings carry the
second they start at; `sheet` writes the frames of a span as one picture whose tiles are timed.
"""

from __future__ import annotations

import math
import re
from pathlib import Path

from . import media

WIDTH = 320            # analysis width: motion and black survive it, compression noise mostly does not
BLACK_MAX = 40         # brightest luma of a black frame (video black is 16): white text on black is not black
STILL = 0.015          # mean change (0-255) below which nothing moved: a re-encoded held frame stays under it,
#                        a 16 px bar crossing a 720p picture in 3 s does not
MOVING = 0.2           # mean change of a shot that is plainly in motion
REPEAT = 0.1           # a repeated frame, re-encoded, changes under a tenth of what its neighbours change
SCENE = 10.0           # FFmpeg scdet's own default threshold
MIN_FROZEN = 0.5       # seconds; a shorter hold is normal cutting rhythm
MIN_BLACK = 0.05       # seconds; one or two black frames is a visible flash
MIN_SILENCE = 1.0
SILENCE_DB = -50
LIST_LIMIT = 40        # per list, so a long film stays a readable answer
SPAN_FINDINGS = 6      # more spans of one kind than this become one finding
TILE_WIDTH = 480
MAX_TILES = 64

_FRAME = re.compile(r"^frame:\d+\s+pts:\S+\s+pts_time:(\S+)")
_VALUE = re.compile(r"^lavfi\.(signalstats\.YAVG|signalstats\.YMAX|signalstats\.[YUV]DIF|scd\.score)=(\S+)")
_SILENCE = re.compile(r"silence_(start|end): (-?[\d.]+)")


def _frames(stdout: str) -> list[dict]:
    out: list[dict] = []
    for line in stdout.splitlines():
        if m := _FRAME.match(line):
            out.append({"t": media._number(m.group(1)) or 0.0, "YAVG": 0.0, "YMAX": 255.0, "diff": 0.0, "score": 0.0})
        elif out and (m := _VALUE.match(line)):
            key, value = m.group(1).rsplit(".", 1)[1], media._number(m.group(2)) or 0.0
            if key.endswith("DIF"):  # the channel that changed most, so a colour-only change counts
                key, value = "diff", max(out[-1]["diff"], value)
            out[-1][key] = value
    return out


def _runs(frames: list[dict], hit, step: float, minimum: float) -> list[dict]:
    """Spans of consecutive frames where `hit(i)`, at least `minimum` seconds long."""
    spans: list[tuple[int, int]] = []
    for i in range(len(frames)):
        if hit(i):
            if spans and spans[-1][1] == i - 1:
                spans[-1] = (spans[-1][0], i)
            else:
                spans.append((i, i))
    out = []
    for a, b in spans:
        end = frames[b + 1]["t"] if b + 1 < len(frames) else frames[b]["t"] + step
        if end - frames[a]["t"] >= minimum - 1e-6:
            out.append({"start": round(frames[a]["t"], 3), "end": round(end, 3),
                        "seconds": round(end - frames[a]["t"], 3)})
    return out


def _repeats(frames: list[dict]) -> int:
    """Frames that repeat the one before while the picture is moving on both sides: a stutter, or
    footage converted up from a lower frame rate. Repeats inside a real hold are not counted."""
    diffs = [f["diff"] for f in frames]
    count = 0
    for i in range(1, len(diffs)):
        around = min(max(diffs[max(1, i - 3):i], default=0.0), max(diffs[i + 1:i + 4], default=0.0))
        count += around > MOVING and diffs[i] < max(STILL, around * REPEAT)
    return count


def _motion(frames: list[dict], start: float) -> list[float]:
    """Mean change per frame for each second: near 0 is a still, about 1-5 ordinary movement."""
    seconds: dict[int, list[float]] = {}
    for f in frames[1:]:
        seconds.setdefault(int(f["t"] - start), []).append(f["diff"])
    if not seconds:
        return []
    return [round(sum(v) / len(v), 2) if (v := seconds.get(i)) else 0.0 for i in range(max(seconds) + 1)]


def _audio(ffmpeg: str, src: Path, meta: dict, pre: list[str], post: list[str], offset: float) -> dict:
    proc = media._run_proc([
        ffmpeg, "-hide_banner", "-nostdin", "-nostats", "-v", "info", *pre, "-i", media._arg(src), *post,
        "-map", f"0:{meta['audio_stream']}", "-vn", "-sn", "-dn",
        "-af", f"silencedetect=n={SILENCE_DB}dB:d={MIN_SILENCE:g},loudnorm=print_format=json", "-f", "null", "-"])
    measured = media._parse_loudnorm(proc.stderr) or {}
    silence: list[dict] = []
    for kind, value in _SILENCE.findall(proc.stderr):
        at = round(max(0.0, float(value)) + offset, 3)
        if kind == "start":
            silence.append({"start": at, "end": None, "seconds": None})
        elif silence:
            silence[-1].update(end=at, seconds=round(at - silence[-1]["start"], 3))
    return {"lufs": measured.get("input_i"), "true_peak_dbtp": measured.get("input_tp"),
            "loudness_range": measured.get("input_lra"), "silent": media._is_silent(measured), "silence": silence}


def _cap(items: list) -> list:
    return items[:LIST_LIMIT]


def inspect(ffmpeg: str, src: Path, *, start: float | None = None, end: float | None = None,
            sheet: Path | None = None, tiles: int = 12) -> dict:
    """Measure a clip over time and list what a viewer would notice; optionally write a timed sheet."""
    if not 1 <= tiles <= MAX_TILES:
        raise media.UsageError(f"--tiles must be 1 to {MAX_TILES}, not {tiles}")
    meta = media.info(ffmpeg, src)
    if sheet is not None:
        media._require_video(meta)
        sheet = media._output(src, sheet, media.IMAGE_SUFFIXES, "sheet")
    pre, post, window = media._trim(meta, start, end)
    offset = start or 0.0
    result: dict = {"path": str(src), "span": window, "duration": meta["duration"], "fps": meta["avg_fps"]}
    findings: list[dict] = []

    def add(kind: str, spans: list[dict], say: str) -> None:
        if len(spans) > SPAN_FINDINGS:
            total = round(sum(s["seconds"] for s in spans), 3)
            findings.append({"kind": kind, "at": spans[0]["start"], "seconds": total,
                             "say": f"{say} ({len(spans)} spans in all; the list has them)"})
            return
        findings.extend({"kind": kind, "at": s["start"], "seconds": s["seconds"], "say": say} for s in spans)

    if meta["video"]:
        base = offset
        chain = (f"scale={WIDTH}:-2:flags=area:out_range=tv,format=yuv420p,scdet=threshold={SCENE:g},signalstats,"
                 "metadata=mode=print:file=-")

        def decode(seek: list[str], length: list[str]) -> list[dict]:
            return _frames(media._run([
                ffmpeg, "-hide_banner", "-nostdin", "-nostats", "-v", "error", *seek, "-i", media._arg(src), *length,
                "-map", f"0:{meta['video_stream']}", "-an", "-sn", "-dn", "-fps_mode", "passthrough",
                "-vf", chain, "-f", "null", "-"]))

        frames = decode(pre, post)
        if not frames and pre:  # an input seek can decode nothing (MPEG-TS, sparse keyframes): cut after decoding
            pre, post, base = [], [], 0.0
            frames = [f for f in decode([], []) if offset <= f["t"] < (end if end is not None else math.inf)]
        if not frames:
            raise media.VideoError("no video frame could be decoded in this span",
                                   hint="try another --start, or check the source with `videoforge info`")
        for f in frames:
            f["t"] += base
        first = frames[0]["t"]
        step = (frames[-1]["t"] - first) / (len(frames) - 1) if len(frames) > 1 else 1 / (meta["avg_fps"] or 25)
        black = _runs(frames, lambda i: frames[i]["YMAX"] <= BLACK_MAX, step, MIN_BLACK)

        def in_black(i: int) -> bool:
            return any(b["start"] <= round(frames[i]["t"], 3) < b["end"] for b in black)

        frozen = _runs(frames, lambda i: i > 0 and frames[i]["diff"] < STILL and not in_black(i), step,
                       MIN_FROZEN)
        cuts = [round(f["t"], 3) for f in frames[1:] if f["score"] >= SCENE]
        repeats = _repeats(frames)
        gaps = [{"start": round(a["t"], 3), "end": round(b["t"], 3), "seconds": round(b["t"] - a["t"], 3)}
                for a, b in zip(frames, frames[1:], strict=False) if b["t"] - a["t"] > max(0.1, step * 2.5)]
        moving = [f["diff"] for f in frames[1:]]
        motion = _motion(frames, first)
        group = max(1, math.ceil(len(motion) / LIST_LIMIT))
        result.update({
            "frames": len(frames),
            "shots": len(cuts) + 1, "cuts": _cap(cuts),
            "black": _cap(black), "frozen": _cap(frozen),
            "frozen_seconds": round(sum(s["seconds"] for s in frozen), 3), "timestamp_gaps": _cap(gaps),
            "repeated_frames": repeats,
            "unique_fps": round((len(frames) - repeats) / (len(frames) * step), 2) if step else None,
            "motion": {"mean": round(sum(moving) / len(moving), 3) if moving else 0.0, "seconds_per_value": group,
                       "values": [round(sum(motion[i:i + group]) / len(motion[i:i + group]), 2)
                                  for i in range(0, len(motion), group)]},
            "brightness": {"mean": round(sum(f["YAVG"] for f in frames) / len(frames), 1),
                           "darkest": round(min(f["YAVG"] for f in frames), 1),
                           "brightest": round(max(f["YAVG"] for f in frames), 1), "scale": "luma 16 black, 235 white"},
        })
        add("black", black, "the picture is black")
        add("frozen", frozen, "nothing moves: a held frame, a still, or a hung capture")
        add("timestamp_gap", gaps, "no frame for this long: playback holds the last picture")
        if repeats > max(2, len(frames) * 0.02):
            findings.append({"kind": "repeated_frames", "at": first, "seconds": None,
                             "say": f"{repeats} of {len(frames)} frames repeat the one before while the shot moves: "
                                    "stutter, or footage raised from a lower frame rate"})
    if meta["video"] and meta["audio"] and not window and meta["video_duration"] and meta["audio_duration"]:
        short = meta["video_duration"] - meta["audio_duration"]
        if abs(short) > 0.5:
            findings.append({"kind": "length_mismatch",
                             "at": round(min(meta["video_duration"], meta["audio_duration"]), 3),
                             "seconds": round(abs(short), 3),
                             "say": f"the {'sound' if short > 0 else 'picture'} ends before the "
                                    f"{'picture' if short > 0 else 'sound'}"})
    if meta["audio"]:
        audio = _audio(ffmpeg, src, meta, pre, post, offset)
        result["audio"] = {**audio, "silence": _cap(audio["silence"])}
        if audio["silent"]:
            findings.append({"kind": "silent_track", "at": offset, "seconds": None,
                             "say": "there is an audio track and it carries no sound"})
        else:
            add("silence", audio["silence"], f"no sound above {SILENCE_DB} dB")
        if (audio["true_peak_dbtp"] or -99.0) > 0.0:
            findings.append({"kind": "clipping", "at": offset, "seconds": None,
                             "say": f"true peak {audio['true_peak_dbtp']:g} dBTP is over full scale"})
    else:
        result["audio"] = None
    findings.sort(key=lambda f: f["at"])
    result["findings"] = _cap(findings)
    result["findings_total"] = len(findings)
    if sheet is not None:
        result["sheet"] = _sheet(ffmpeg, src, meta, sheet, tiles, frames, step, pre, base)
    result["note"] = ("measured, not judged: a hold, a black or a silence can be intended. Motion is mean change "
                      "per frame (0-255). Look closer with --start/--end and --sheet")
    return result


def _sheet(ffmpeg: str, src: Path, meta: dict, out: Path, tiles: int, frames: list[dict], step: float,
           seek: list[str], base: float) -> dict:
    """`tiles` evenly spaced frames in reading order as one picture, with the second each tile shows."""
    count = min(tiles, len(frames))
    columns = math.ceil(math.sqrt(count * (0.6 if meta["display_width"] >= meta["display_height"] else 1.8)))
    columns = min(count, max(1, columns))
    rows = math.ceil(count / columns)
    times = [frames[round(i * (len(frames) - 1) / max(1, count - 1))]["t"] for i in range(count)]
    # Decode once and keep exactly these frames; half a frame of slack absorbs timestamp rounding.
    marks = [t - base - step / 2 for t in times]
    chain = ["select='" + "+".join(f"gte(pts*TB,{m:.4f})*(isnan(prev_pts)+lt(prev_pts*TB,{m:.4f}))"
                                   for m in marks) + "'"]
    if tone := media.sdr_filter(ffmpeg, meta):
        chain.append(tone)
    if media._needs_sar_fix(meta):
        chain.append("scale=trunc(iw*sar/2)*2:ih:flags=lanczos,setsar=1")
    chain += [f"scale='min({TILE_WIDTH},iw)':-2:flags=lanczos", f"tile={columns}x{rows}:padding=4:color=0x808080"]
    with media._atomic(out) as tmp:
        media._run([ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y", *seek,
                    "-i", media._arg(src), "-map", f"0:{meta['video_stream']}", "-an", "-sn", "-dn",
                    "-vf", ",".join(chain), "-frames:v", "1", "-update", "1",
                    *(["-q:v", "2"] if out.suffix.lower() != ".png" else []), str(tmp)])
    return {"path": str(out), "columns": columns, "rows": rows, "order": "left to right, top to bottom",
            "times": [round(t, 3) for t in times]}
