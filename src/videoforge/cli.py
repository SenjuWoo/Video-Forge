"""Video-Forge CLI.

One JSON document on stdout for every command (success and failure alike,
usage errors included). A failure also prints one plain line on stderr,
mirroring AssetForge, unless `--json` was given: then stderr stays empty and
the envelope's `fix` and `next` carry the follow-up. `--help` and `--version`
print text. JSON is indented on a terminal and compact otherwise.
Exit codes: 0 ok, 2 usage, 3 input missing, 4 provider unavailable,
5 doctor or check FAIL, 6 run failure.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import traceback
from pathlib import Path

from . import __version__, captions, composition, inspection, media, providers

PROG = "videoforge"
EXIT_CODES = {"0": "ok", "2": "usage", "3": "input missing", "4": "provider unavailable",
              "5": "doctor or check FAIL", "6": "run failure"}

# plan routing: synonyms a request may use for each command, and the concrete line to run next
ROUTES: dict[str, tuple[str, str]] = {
    "doctor": ("health check setup diagnose broken missing install installed ready working ffmpeg",
               f"{PROG} doctor --json"),
    "providers": ("tools versions paths installed external programs",
                  f"{PROG} providers --json"),
    "info": ("probe inspect metadata details resolution dimensions framerate duration codec length",
             f"{PROG} info SRC --json"),
    "inspect": ("watch see look view check verify quality qc wrong broken glitch frozen freeze stuck black flash "
                "stutter judder lag choppy smooth motion movement cuts scenes shots silence silent contact sheet "
                "frames timeline analyze analyse measure prove happens",
                f"{PROG} inspect SRC --sheet SHEET.png --json"),
    "loudness": ("loud volume level levels measure meter peak lufs audio",
                 f"{PROG} loudness SRC --json"),
    "reframe": ("crop resize aspect ratio square landscape horizontal letterbox reshape",
                f"{PROG} reframe SRC OUT.mp4 --aspect 9:16 --json"),
    "export": ("vertical portrait short shorts reel reels tiktok youtube instagram upload publish platform "
               "normalize normalise volume lufs",
               f"{PROG} export SRC OUT.mp4 --preset shorts --json"),
    "burn": ("burn hardcode hardsub subtitles subtitle overlay open captions onto",
             f"{PROG} burn SRC CAPTIONS.srt OUT.mp4 --json"),
    "thumbnail": ("cover poster still image picture screenshot preview grab",
                  f"{PROG} thumbnail SRC OUT.jpg --json"),
    "captions": ("transcribe transcript transcription add create generate subtitles subtitle srt vtt speech spoken "
                 "dialogue whisper text",
                 f"{PROG} captions SRC OUT.srt --json"),
    "compose": ("html composition project starter start scaffold template blank create write begin intro title card "
                "lower third motion graphics animation",
                f"{PROG} compose DIR --size 1080x1920 --json"),
    "check": ("html composition project lint validate contrast overflow layout errors page before render",
              f"{PROG} check PROJECT --json"),
    "snapshot": ("html composition project stills preview look page before render",
                 f"{PROG} snapshot PROJECT OUTDIR --json"),
    "render": ("html css javascript animation animated motion graphics composition title card intro transparent "
               "overlay alpha webm template variables",
               f"{PROG} render PROJECT OUT.mp4 --json"),
    "fetch": ("download youtube url link web online internet save yt-dlp",
              f"{PROG} fetch -- URL OUTDIR --json"),
}

_DOCTOR_NEXT = f"{PROG} doctor --json"


def _emit(payload: dict) -> None:
    # allow_nan=False: NaN/Infinity are not JSON; a stray one fails loudly here
    indent = 2 if sys.stdout.isatty() else None
    print(json.dumps(payload, indent=indent, separators=None if indent else (",", ":"), allow_nan=False))


def _capabilities_next(command: str | None) -> str:
    return f"{PROG} capabilities {command} --json" if command else f"{PROG} capabilities --json"


def _follow_up(kind: str, hint: str | None, command: str | None) -> tuple[str, str]:
    """(fix, next) for an error: what to change, and the exact command to run next."""
    if kind in ("usage", "input_missing"):
        nxt = _capabilities_next(command)
        default = ("correct the arguments; next lists them" if kind == "usage"
                   else "check the path: it must name an existing file (or project folder)")
    else:
        nxt = _DOCTOR_NEXT
        default = "read error.message; doctor reports each provider with its fix"
    return hint or default, nxt


def _error(message: str, code: int, kind: str, hint: str | None = None, *, command: str | None = None,
           next_cmd: str | None = None, fix: str | None = None, quiet: bool = False) -> int:
    error: dict = {"message": message, "code": code, "kind": kind}
    if hint:
        error["hint"] = hint
    default_fix, nxt = _follow_up(kind, hint, command)
    _emit({"error": error, "fix": fix or default_fix, "next": next_cmd or nxt})
    if not quiet:  # --json: the envelope is the whole answer, stderr stays empty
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
    checks = []
    for p in items:
        check = {
            "id": p["id"],
            "required": p["required"],
            "available": p["available"],
            "status": "PASS" if p["available"] else ("FAIL" if p["required"] else "WARNING"),
            "reason": p["reason"],
        }
        if not p["available"] and p.get("install_hint"):
            check["fix"] = p["install_hint"]
        checks.append(check)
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
            _emit(agent.plan(" ".join(args.request), parser, PROG, routes=ROUTES))
        elif args.name:
            match = [c for c in agent.commands(parser) if c["command"] == args.name]
            if not match:
                raise media.UsageError(f"unknown command {args.name!r}",
                                       hint=f"{PROG} capabilities --json lists the commands")
            _emit({"schema": 1, "version": __version__, **match[0]})
        elif args.full:
            _emit({"schema": 1, "version": __version__, "commands": agent.commands(parser),
                   "exit_codes": EXIT_CODES})
        else:
            _emit({"schema": 1, "version": __version__, "commands": agent.brief(parser),
                   "exit_codes": EXIT_CODES,
                   "next": f"{PROG} capabilities <command> --json for its arguments; "
                           f"{PROG} plan \"<request>\" --json to route; --full lists every argument"})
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
        _emit(composition.render(Path(args.src), Path(args.out), args.quality, fps=args.fps, variables=args.variables,
                                 start=media.parse_time(args.start), end=media.parse_time(args.end),
                                 allow_missing=args.allow_missing))
        return 0
    if command == "compose":
        _emit(composition.compose(Path(args.outdir), size=args.size, duration=args.duration, fps=args.fps,
                                  title=args.title, subtitle=args.subtitle))
        return 0
    if command == "check":
        verdict = composition.check(Path(args.src), strict=args.strict, at=args.at)
        _emit(verdict)
        return 0 if verdict["ok"] else composition.CHECK_FAIL
    if command == "snapshot":
        _emit(composition.snapshot(Path(args.src), Path(args.outdir), frames=args.frames, at=args.at))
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
    elif command == "inspect":
        _emit(inspection.inspect(ffmpeg, src, start=start, end=end, sheet=Path(args.sheet) if args.sheet else None,
                                 tiles=args.tiles))
    elif command == "loudness":
        _emit(media.loudness(ffmpeg, src, args.target, start, end))
    elif command == "reframe":
        _emit(media.reframe(ffmpeg, src, Path(args.out), args.aspect, args.fit, args.size, start=start, end=end,
                            focus=args.focus, crf=args.crf, **_caption_args(args)))
    elif command == "export":
        _emit(media.export_platform(ffmpeg, src, Path(args.out), args.preset, start=start, end=end, fit=args.fit,
                                    focus=args.focus, lufs=args.lufs, crf=args.crf, size=args.size,
                                    **_caption_args(args)))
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
        sub = self.prog.split(" ", 1)[1] if " " in self.prog else None
        exc = media.UsageError(f"{self.prog}: {message}", hint=f"{self.prog} --help")
        exc.next_cmd = _capabilities_next(sub)
        exc.fix = f"correct the arguments ({message}); next lists them"
        raise exc


SRC_HELP = "input clip (a video or audio file)"
PROJECT_HELP = "HyperFrames project folder (its index.html is the composition)"
CRF_HELP = f"x264 quality, lower is better (default {media.DEFAULT_CRF})"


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
    p.add_argument("--full", action="store_true", help="every command with every argument (default: one line each)")
    _json_flag(p)

    p = sub.add_parser("plan", help="route a plain-language request to the commands that fit")
    p.add_argument("request", nargs="+", help='what you want, e.g. "vertical short with captions"')
    _json_flag(p)

    p = sub.add_parser("info", help="size, fps, duration, codecs, rotation, SAR, audio facts")
    p.add_argument("src", help=SRC_HELP)
    _json_flag(p)

    p = sub.add_parser("inspect", help="what happens over time, measured: frozen, black, stutter, cuts, motion, "
                       "silence, clipping, plus a timed contact sheet")
    p.add_argument("src", help=SRC_HELP)
    p.add_argument("--sheet", help=".png/.jpg to write: evenly spaced frames of the span in one picture; the answer "
                   "lists the second each tile shows")
    p.add_argument("--tiles", type=int, default=12, help="frames on the sheet, 1-64 (default 12)")
    _trim_flags(p)
    _json_flag(p)

    p = sub.add_parser("loudness", help="integrated LUFS / LRA / true peak")
    p.add_argument("src", help=SRC_HELP)
    p.add_argument("--target", type=float, default=-14.0, help="LUFS target for the predicted output (default -14)")
    _trim_flags(p)
    _json_flag(p)

    p = sub.add_parser("reframe", help="crop, pad or blur-fill to a platform shape")
    p.add_argument("src", help=SRC_HELP)
    p.add_argument("out", help="MP4/M4V/MOV to write")
    p.add_argument("--aspect", default="9:16", choices=list(media.ASPECT_SIZES),
                   help="target aspect ratio at its canonical platform size (default 9:16)")
    p.add_argument("--fit", default="crop", choices=list(media.FITS),
                   help="crop fills the frame, pad letterboxes, blur fills with a blurred copy (default crop)")
    p.add_argument("--size", help="explicit WxH (even dimensions); overrides the canonical size for the aspect")
    p.add_argument("--focus", help="crop position X or X,Y from 0 to 1 (default 0.5,0.5 = centre)")
    p.add_argument("--crf", type=int, default=media.DEFAULT_CRF, help="x264 quality, lower is better (default 18)")
    p.add_argument("--captions", help="caption file (.srt/.vtt/.ass) to burn in at the output size; cue times are the "
                   "source's (kept in sync with --start)")
    _style_flags(p)
    _trim_flags(p)
    _json_flag(p)

    p = sub.add_parser("export", help="platform preset: shape + two-pass loudness, measured before/after")
    p.add_argument("src", help=SRC_HELP)
    p.add_argument("out", help="MP4/M4V/MOV to write")
    p.add_argument("--preset", default="shorts", choices=list(media.PLATFORM_PRESETS),
                   help="platform shape and loudness target (default shorts: 1080x1920, -14 LUFS; youtube is 1920x1080 "
                        "or, when the source fills it, 1440p/4K/8K)")
    p.add_argument("--size", help="explicit WxH (even dimensions) instead of the preset's size")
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
    p.add_argument("src", help=SRC_HELP)
    p.add_argument("captions", help="caption file (.srt/.vtt/.ass)")
    p.add_argument("out", help="MP4/M4V/MOV to write")
    p.add_argument("--crf", type=int, default=media.DEFAULT_CRF, help=CRF_HELP)
    _style_flags(p)
    _json_flag(p)

    p = sub.add_parser("thumbnail", help="one still (PNG/JPG): a timed or the most representative frame")
    p.add_argument("src", help=SRC_HELP)
    p.add_argument("out", help=".png or .jpg to write")
    p.add_argument("--at", help="frame time (seconds or [hh:]mm:ss[.ms]); default a representative frame")
    p.add_argument("--size", help="crop-fill to WxH (even), e.g. 1280x720")
    _json_flag(p)

    p = sub.add_parser("captions", help="timed SRT/VTT from speech (AssetForge Whisper runtime, read-only)")
    p.add_argument("src", help=SRC_HELP)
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

    p = sub.add_parser("compose", help="write a starter HTML composition that passes check (needs no provider)")
    p.add_argument("outdir", help="project folder to create; an existing index.html is never overwritten")
    p.add_argument("--size", default="1080x1920", help="WxH in even pixels (default 1080x1920)")
    p.add_argument("--duration", type=float, default=6.0, help="seconds, at least 3 (default 6)")
    p.add_argument("--fps", default="30", help="frame rate, 1-240 or a ratio like 30000/1001 (default 30)")
    p.add_argument("--title", default="Your title", help="headline text, also the template variable title")
    p.add_argument("--subtitle", default="One line that says why it matters",
                   help="second line, also the template variable subtitle")
    _json_flag(p)

    p = sub.add_parser("check", help="gate an HTML composition (HyperFrames): lint, missing files, overflow, contrast, "
                       "dead stretches; exit 5 on FAIL")
    p.add_argument("src", help=PROJECT_HELP)
    p.add_argument("--strict", action="store_true", help="fail on warnings too")
    p.add_argument("--at", help="look at these seconds, comma-separated (default: spread over the video)")
    _json_flag(p)

    p = sub.add_parser("snapshot", help="stills of an HTML composition and one labelled sheet, without rendering")
    p.add_argument("src", help=PROJECT_HELP)
    p.add_argument("outdir", help="folder for frame-*.png and contact-sheet.jpg (same names are replaced)")
    p.add_argument("--frames", type=int, default=6, help="evenly spaced stills, 1-64 (default 6)")
    p.add_argument("--at", help="exact seconds instead, comma-separated, e.g. 0.5,2,4.5")
    _json_flag(p)

    p = sub.add_parser("render", help="render an HTML composition (HyperFrames) to MP4, or MOV/WebM with transparency")
    p.add_argument("src", help=PROJECT_HELP)
    p.add_argument("out", help=".mp4, or .mov (ProRes 4444) / .webm (VP9) to keep a transparent background")
    p.add_argument("--quality", default="standard", choices=["draft", "standard", "high"],
                   help="HyperFrames render quality; draft is fastest (default standard)")
    p.add_argument("--fps", help="frame rate, 1-240 or a ratio (default: the page's data-fps, else 30)")
    p.add_argument("--variables", help="template values: a JSON file, or inline JSON; an undeclared name fails")
    p.add_argument("--allow-missing", action="store_true",
                   help="finish even if an image, video or font did not load (default: fail)")
    _trim_flags(p)
    _json_flag(p)

    p = sub.add_parser("fetch", help="download source footage with yt-dlp")
    p.add_argument("url", help="http(s) URL; put it after -- so it is never read as an option")
    p.add_argument("outdir", help="folder to download into (created if missing)")
    p.add_argument("--playlist", action="store_true", help="download a whole playlist (default: one video)")
    p.add_argument("--max-height", type=int, help="cap the picture height, e.g. 1080")
    _json_flag(p)
    return parser


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    quiet = "--json" in argv
    parser = build_parser()
    command = None
    try:
        args = parser.parse_args(argv)
        command = args.command
        if not command:
            raise media.UsageError("no command given", hint=f"{PROG} --help")
        return _dispatch(args)
    except media.VideoError as exc:
        return _error(str(exc), exc.code, exc.kind, exc.hint, command=command,
                      next_cmd=getattr(exc, "next_cmd", None), fix=getattr(exc, "fix", None), quiet=quiet)
    except BrokenPipeError:
        return 6
    except KeyboardInterrupt:
        return _error("interrupted", 6, "interrupted", command=command, quiet=quiet)
    except Exception as exc:  # the contract holds even for a bug: JSON on stdout, exit 6
        if os.environ.get("VIDEOFORGE_DEBUG"):
            traceback.print_exc()
        return _error(f"internal error: {type(exc).__name__}: {exc}", 6, "internal_error",
                      "set VIDEOFORGE_DEBUG=1 for the traceback", command=command, quiet=quiet)


if __name__ == "__main__":
    raise SystemExit(main())
