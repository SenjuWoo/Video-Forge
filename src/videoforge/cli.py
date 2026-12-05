"""Video-Forge CLI.

One JSON document on stdout for every command (success and failure alike; a
plain one-line message also goes to stderr on failure, mirroring AssetForge).
Exit codes: 0 ok, 2 usage, 3 input missing, 4 provider unavailable,
5 doctor FAIL, 6 run failure.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__, captions, media, providers


def _emit(payload: dict) -> None:
    print(json.dumps(payload, indent=2))


def _error(message: str, code: int, kind: str, hint: str | None = None) -> int:
    error: dict = {"message": message, "code": code, "kind": kind}
    if hint:
        error["hint"] = hint
    _emit({"error": error})
    print(message, file=sys.stderr)
    return code


def _ffmpeg() -> str:
    provider = providers.ffmpeg_provider()
    if not provider["available"]:
        raise media.ProviderUnavailable(
            provider["reason"] or "ffmpeg is not available",
        )
    return provider["path"]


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


def _dispatch(args: argparse.Namespace) -> int:
    if args.command == "doctor":
        return _doctor()
    if args.command == "providers":
        _emit({"schema": 1, "version": __version__, "providers": providers.all_providers()})
        return 0

    if args.command == "captions":
        # Handled before the FFmpeg gate: captions checks its own providers so a
        # missing speech runtime reports its own hint (exit 4) even where
        # FFmpeg is absent, and a missing input reports exit 3 first.
        _emit(captions.captions(Path(args.src), Path(args.out), args.format, args.language))
        return 0
    if args.command == "render":
        _emit(media.render_project(Path(args.src), Path(args.out), args.quality))
        return 0

    ffmpeg = _ffmpeg()
    if args.command == "info":
        _emit(media.info(ffmpeg, Path(args.src)))
        return 0
    if args.command == "loudness":
        _emit(media.loudness(ffmpeg, Path(args.src), args.target))
        return 0
    if args.command == "reframe":
        _emit(media.reframe(ffmpeg, Path(args.src), Path(args.out), args.aspect, args.fit, args.size))
        return 0
    if args.command == "export":
        _emit(media.export_platform(ffmpeg, Path(args.src), Path(args.out), args.preset))
        return 0
    if args.command == "fetch":
        provider = providers.yt_dlp_provider()
        if not provider["available"]:
            raise media.ProviderUnavailable(provider["reason"] or "yt-dlp is not available")
        _emit(media.fetch(provider["path"], args.url, Path(args.outdir)))
        return 0
    return 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="videoforge", description=__doc__.splitlines()[0])
    parser.add_argument("--version", action="version", version=f"videoforge {__version__}")
    sub = parser.add_subparsers(dest="command")

    for name in ("doctor", "providers"):
        p = sub.add_parser(name)
        p.add_argument("--json", action="store_true", help="accepted for symmetry; output is always JSON")

    p = sub.add_parser("info")
    p.add_argument("src")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("loudness")
    p.add_argument("src")
    p.add_argument("--target", type=float, default=-14.0, help="LUFS target for the predicted output (default -14)")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("reframe")
    p.add_argument("src")
    p.add_argument("out")
    p.add_argument("--aspect", default="9:16", choices=["9:16", "16:9", "1:1"])
    p.add_argument("--fit", default="crop", choices=["crop", "pad"])
    p.add_argument("--size", help="explicit WxH (even dimensions); overrides the canonical size for the aspect")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("export")
    p.add_argument("src")
    p.add_argument("out")
    p.add_argument("--preset", default="shorts", choices=["shorts", "reels", "youtube"])
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("captions")
    p.add_argument("src")
    p.add_argument("out", help="caption file to write (.srt or .vtt)")
    p.add_argument("--format", choices=["srt", "vtt"], help="caption format (default: from the output suffix, else srt)")
    p.add_argument("--language", help="optional spoken language (e.g. en); default auto-detect")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("render")
    p.add_argument("src", help="HyperFrames project folder (its index.html is the composition)")
    p.add_argument("out", help="MP4 to write")
    p.add_argument("--quality", default="standard", choices=["draft", "standard", "high"])
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("fetch")
    p.add_argument("url")
    p.add_argument("outdir")
    p.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help(sys.stderr)
        return 2
    try:
        return _dispatch(args)
    except media.ProviderUnavailable as exc:
        if "audio-setup speech" in str(exc):
            hint = "assetforge audio-setup speech"
        elif "ffmpeg" in str(exc).lower() or "ffprobe" in str(exc).lower():
            hint = "install FFmpeg (winget install Gyan.FFmpeg) or set FFMPEG_EXE"
        else:
            hint = "see `videoforge providers --json`"
        return _error(str(exc), exc.code, exc.kind, hint)
    except media.InputMissing as exc:
        return _error(str(exc), exc.code, exc.kind)
    except media.VideoError as exc:
        return _error(str(exc), exc.code, exc.kind)
    except BrokenPipeError:
        return 6


if __name__ == "__main__":
    raise SystemExit(main())
