"""Video-Forge CLI.

One JSON document on stdout for every command (success and failure alike,
usage errors included; a plain one-line message also goes to stderr on
failure, mirroring AssetForge). `--help` and `--version` print text.
Exit codes: 0 ok, 2 usage, 3 input missing, 4 provider unavailable,
5 doctor FAIL, 6 run failure.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import traceback
from pathlib import Path

from . import __version__, captions, media, providers


def _emit(payload: dict) -> None:
    # allow_nan=False: NaN/Infinity are not JSON; a stray one fails loudly here
    print(json.dumps(payload, indent=2, allow_nan=False))


def _error(message: str, code: int, kind: str, hint: str | None = None) -> int:
    error: dict = {"message": message, "code": code, "kind": kind}
    if hint:
        error["hint"] = hint
    _emit({"error": error})
    print(message.splitlines()[0] if message else kind, file=sys.stderr)
    return code


def _ffmpeg() -> str:
    """The ffmpeg path for a media command, by path resolution only (no version probe)."""
    ffmpeg, ffprobe, reason = providers.ffmpeg_tools()
    if not (ffmpeg and ffprobe):
        raise media.ProviderUnavailable(reason or "ffmpeg is not available", hint=providers.FFMPEG_HINT)
    return ffmpeg


def _doctor() -> int:
    items = providers.all_providers()
    checks = [
        {
            "id": p["id"],
            "required": p["required"],
            "available": p["available"],
            "status": "PASS" if p["available"] else ("FAIL" if p["required"] else "WARNING"),
            "reason": p["reason"],
        }
        for p in items
    ]
    failed = any(c["status"] == "FAIL" for c in checks)
    _emit({
        "schema": 1,
        "version": __version__,
        "status": "FAIL" if failed else "PASS",
        "checks": checks,
        "providers": items,
    })
    return 5 if failed else 0


def _caption_args(args: argparse.Namespace) -> dict:
    return {
        "captions": Path(args.captions) if getattr(args, "captions", None) else None,
        "style": getattr(args, "style", None),
        "font_size": getattr(args, "font_size", None),
    }


def _dispatch(args: argparse.Namespace) -> int:
    command = args.command
    if command in ("capabilities", "plan"):
        from . import agent
        parser = build_parser()
        if command == "plan":
            _emit(agent.plan(" ".join(args.request), parser, "videoforge"))
        elif args.name:
            match = [c for c in agent.commands(parser) if c["command"] == args.name]
            if not match:
                raise media.UsageError(f"unknown command {args.name!r}", hint="videoforge capabilities")
            _emit({"schema": 1, "version": __version__, **match[0]})
        else:
            _emit({"schema": 1, "version": __version__, "commands": agent.brief(parser),
                   "exit_codes": {"0": "ok", "2": "usage", "3": "input missing", "4": "provider unavailable",
                                  "5": "doctor FAIL", "6": "run failure"},
                   "next": "videoforge capabilities <command> for its arguments; "
                           "videoforge plan \"<request>\" to route"})
        return 0
    if command == "doctor":
        return _doctor()
    if command == "providers":
        _emit({"schema": 1, "version": __version__, "providers": providers.all_providers()})
        return 0
    if command == "captions":
        # captions checks its own providers: a missing input reports exit 3
        # first, and a missing speech runtime its own hint, even without FFmpeg.
        _emit(captions.captions(Path(args.src), Path(args.out), args.format, args.language,
                                max_chars=args.max_chars, lines=args.lines, words=args.words,
                                max_duration=args.max_duration))
        return 0
    if command == "render":
        _emit(media.render_project(Path(args.src), Path(args.out), args.quality))
        return 0
    if command == "fetch":
        path, reason = providers.yt_dlp_path()
        if not path:
            raise media.ProviderUnavailable(reason or "yt-dlp is not available", hint=providers.YTDLP_HINT)
        ffmpeg, _, _ = providers.ffmpeg_tools()
        _emit(media.fetch(path, args.url, Path(args.outdir), playlist=args.playlist,
                          max_height=args.max_height, ffmpeg=ffmpeg))
        return 0

    src = Path(args.src)
    media._require_input(src)  # exit 3 before any provider check, as for captions
    ffmpeg = _ffmpeg()
    start, end = media.parse_time(getattr(args, "start", None)), media.parse_time(getattr(args, "end", None))
    if command == "info":
        _emit(media.info(ffmpeg, src))
    elif command == "loudness":
        _emit(media.loudness(ffmpeg, src, args.target, start, end))
    elif command == "reframe":
        _emit(media.reframe(ffmpeg, src, Path(args.out), args.aspect, args.fit, args.size, start=start, end=end,
                            focus=args.focus, crf=args.crf, **_caption_args(args)))
    elif command == "export":
        _emit(media.export_platform(ffmpeg, src, Path(args.out), args.preset, start=start, end=end, fit=args.fit,
                                    focus=args.focus, lufs=args.lufs, crf=args.crf, **_caption_args(args)))
    elif command == "burn":
        _emit(media.burn(ffmpeg, src, Path(args.captions), Path(args.out), style=args.style,
                         font_size=args.font_size, crf=args.crf))
    elif command == "thumbnail":
        _emit(media.thumbnail(ffmpeg, src, Path(args.out), at=media.parse_time(args.at), size=args.size))
    else:  # pragma: no cover - argparse rejects unknown commands
        raise media.UsageError(f"unknown command {command!r}")
    return 0


class _Parser(argparse.ArgumentParser):
    """argparse that raises instead of printing usage and exiting, so usage errors are JSON too."""

    def error(self, message: str):  # type: ignore[override]
        raise media.UsageError(f"{self.prog}: {message}", hint=f"{self.prog} --help")


def _json_flag(p: argparse.ArgumentParser) -> None:
    p.add_argument("--json", action="store_true", help="accepted for symmetry; output is always JSON")


def _trim_flags(p: argparse.ArgumentParser) -> None:
    p.add_argument("--start", help="start time (seconds or [hh:]mm:ss[.ms]); default the beginning")
    p.add_argument("--end", help="end time (seconds or [hh:]mm:ss[.ms]); default the end")


def _style_flags(p: argparse.ArgumentParser) -> None:
    p.add_argument("--style", choices=sorted(media.CAPTION_STYLES),
                   help="burned caption look (default shorts; an .ass file keeps its own styling unless set)")
    p.add_argument("--font-size", type=float, help="caption font size in libass script units (shorts default 13)")


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="videoforge", description=__doc__.splitlines()[0])
    parser.add_argument("--version", action="version", version=f"videoforge {__version__}")
    sub = parser.add_subparsers(dest="command")

    for name, text in (("doctor", "provider checks; exit 5 when FFmpeg is missing"),
                       ("providers", "each external tool: version, path and a use line")):
        _json_flag(sub.add_parser(name, help=text))

    p = sub.add_parser("capabilities", help="every command and its arguments, generated from this parser")
    p.add_argument("name", nargs="?", help="one command: its arguments")
    _json_flag(p)

    p = sub.add_parser("plan", help="route a plain-language request to the commands that fit")
    p.add_argument("request", nargs="+", help='what you want, e.g. "vertical short with captions"')
    _json_flag(p)

    p = sub.add_parser("info", help="size, fps, duration, codecs, rotation, SAR, audio facts")
    p.add_argument("src")
    _json_flag(p)

    p = sub.add_parser("loudness", help="integrated LUFS / LRA / true peak")
    p.add_argument("src")
    p.add_argument("--target", type=float, default=-14.0, help="LUFS target for the predicted output (default -14)")
    _trim_flags(p)
    _json_flag(p)

    p = sub.add_parser("reframe", help="crop, pad or blur-fill to a platform shape")
    p.add_argument("src")
    p.add_argument("out", help="MP4/M4V/MOV to write")
    p.add_argument("--aspect", default="9:16", choices=list(media.ASPECT_SIZES))
    p.add_argument("--fit", default="crop", choices=list(media.FITS))
    p.add_argument("--size", help="explicit WxH (even dimensions); overrides the canonical size for the aspect")
    p.add_argument("--focus", help="crop position X or X,Y from 0 to 1 (default 0.5,0.5 = centre)")
    p.add_argument("--crf", type=int, default=media.DEFAULT_CRF, help="x264 quality, lower is better (default 18)")
    p.add_argument("--captions", help="caption file (.srt/.vtt/.ass) to burn in at the output size; cue times are the "
                   "source's (kept in sync with --start)")
    _style_flags(p)
    _trim_flags(p)
    _json_flag(p)

    p = sub.add_parser("export", help="platform preset: shape + two-pass loudness, measured before/after")
    p.add_argument("src")
    p.add_argument("out", help="MP4/M4V/MOV to write")
    p.add_argument("--preset", default="shorts", choices=list(media.PLATFORM_PRESETS))
    p.add_argument("--fit", choices=list(media.FITS), help="override the preset's fit (crop)")
    p.add_argument("--focus", help="crop position X or X,Y from 0 to 1 (default centre)")
    p.add_argument("--lufs", type=float, help="override the preset's loudness target (default -14)")
    p.add_argument("--crf", type=int, default=media.DEFAULT_CRF, help="x264 quality, lower is better (default 18)")
    p.add_argument("--captions", help="caption file (.srt/.vtt/.ass) to burn in at the output size; cue times are the "
                   "source's (kept in sync with --start)")
    _style_flags(p)
    _trim_flags(p)
    _json_flag(p)

    p = sub.add_parser("burn", help="burn a caption file into the picture at the clip's own size")
    p.add_argument("src")
    p.add_argument("captions", help="caption file (.srt/.vtt/.ass)")
    p.add_argument("out", help="MP4/M4V/MOV to write")
    p.add_argument("--crf", type=int, default=media.DEFAULT_CRF)
    _style_flags(p)
    _json_flag(p)

    p = sub.add_parser("thumbnail", help="one still (PNG/JPG): a timed or the most representative frame")
    p.add_argument("src")
    p.add_argument("out", help=".png or .jpg to write")
    p.add_argument("--at", help="frame time (seconds or [hh:]mm:ss[.ms]); default a representative frame")
    p.add_argument("--size", help="crop-fill to WxH (even), e.g. 1280x720")
    _json_flag(p)

    p = sub.add_parser("captions", help="timed SRT/VTT from speech (AssetForge Whisper runtime, read-only)")
    p.add_argument("src")
    p.add_argument("out", help="caption file to write (.srt or .vtt)")
    p.add_argument("--format", choices=["srt", "vtt"],
                   help="caption format (default: from the output suffix, else srt)")
    p.add_argument("--language", help="optional spoken language (e.g. en); default auto-detect")
    p.add_argument("--max-chars", type=int, default=42,
                   help="characters per caption line (default 42; 0 keeps Whisper's raw segments)")
    p.add_argument("--lines", type=int, default=2, help="lines per caption cue (default 2)")
    p.add_argument("--max-duration", type=float, default=7.0, help="longest cue in seconds (default 7)")
    p.add_argument("--words", action="store_true", help="word-level timings: tighter cues (shorts-style captions)")
    _json_flag(p)

    p = sub.add_parser("render", help="render an HTML composition (HyperFrames) to MP4")
    p.add_argument("src", help="HyperFrames project folder (its index.html is the composition)")
    p.add_argument("out", help="MP4 to write")
    p.add_argument("--quality", default="standard", choices=["draft", "standard", "high"])
    _json_flag(p)

    p = sub.add_parser("fetch", help="download source footage with yt-dlp (the only network command)")
    p.add_argument("url", help="http(s) URL")
    p.add_argument("outdir")
    p.add_argument("--playlist", action="store_true", help="download a whole playlist (default: one video)")
    p.add_argument("--max-height", type=int, help="cap the picture height, e.g. 1080")
    _json_flag(p)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
        if not args.command:
            raise media.UsageError("no command given", hint="videoforge --help")
        return _dispatch(args)
    except media.VideoError as exc:
        return _error(str(exc), exc.code, exc.kind, exc.hint)
    except BrokenPipeError:
        return 6
    except KeyboardInterrupt:
        return _error("interrupted", 6, "interrupted")
    except Exception as exc:  # the contract holds even for a bug: JSON on stdout, exit 6
        if os.environ.get("VIDEOFORGE_DEBUG"):
            traceback.print_exc()
        return _error(f"internal error: {type(exc).__name__}: {exc}", 6, "internal_error",
                      "set VIDEOFORGE_DEBUG=1 for the traceback")


if __name__ == "__main__":
    raise SystemExit(main())
