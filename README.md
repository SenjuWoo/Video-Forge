# Video-Forge

> Editorial video finishing for coding agents — reframe, loudness, platform exports,
> timed and burned-in captions, thumbnails and HTML-to-MP4 renders, one JSON document per command.

[![CI](https://img.shields.io/github/actions/workflow/status/SenjuWoo/Video-Forge/ci.yml?branch=main)](https://github.com/SenjuWoo/Video-Forge/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/SenjuWoo/Video-Forge)](https://github.com/SenjuWoo/Video-Forge/releases)
[![License: MIT](https://img.shields.io/github/license/SenjuWoo/Video-Forge)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](pyproject.toml)

![Video-Forge demo — animated: title card, then feature lines appearing in time order](docs/presentation/demo.gif)

▶ **Demo** — animated preview of a 9-second HTML composition rendered with
`videoforge render` itself (1280×720). GitHub does not play repo-committed MP4 files
inline, so the README shows this GIF; the full-quality [MP4](docs/presentation/demo.mp4)
is in the repo for download.

Video-Forge finishes a clip for people to watch. It is the editorial sibling of
[AssetForge](https://github.com/SenjuWoo/AssetForge): AssetForge owns *asset* video
(seamless loops, exact-length retimes, a timecode strip, frames for atlases) whose output
feeds game engines and wallpaper scenes; Video-Forge owns finishing footage for viewers.
The two share providers by detection (FFmpeg, and AssetForge's Whisper speech runtime
read-only); neither copies the other's code or installs anything.

## What it does

- **Probe** any clip — stored *and displayed* size (phone rotation, anamorphic SAR), fps, duration,
  codecs, audio — before you touch it.
- **Inspect what happens over time** — frozen spans, black flashes, repeated frames (stutter), cuts, motion
  per second, silence and clipping, each with its time, plus an optional contact sheet whose tiles are
  timed. An AI that sees only still images, or none, can check a clip by its numbers.
- **Reframe** to 9:16, 16:9, 1:1 or 4:5 by crop (with a `--focus` point), pad, or blur-fill, at canonical
  platform sizes or an explicit even `WxH`; trim with `--start`/`--end`. Rotated phone footage and
  anamorphic sources are shaped by what a player displays, and HDR phone footage is converted to SDR with
  its mid-tones kept.
- **Measure and fix loudness** — integrated LUFS / LRA / true peak, then **two-pass linear** `loudnorm`
  (the mix is moved, not squashed, whenever the −1.5 dBTP ceiling allows), 48 kHz AAC, with the
  **before and after** numbers and the normalisation used in the same JSON document. Silent tracks are
  reported, not "normalised" into an error.
- **Export platform presets** (`shorts` / `reels` / `tiktok` / `youtube` / `instagram-feed`): canonical
  shape plus loudness to −14 LUFS (`--lufs` to override), optional burned-in captions in the same encode.
  `youtube` keeps a 1440p, 4K or 8K source at that size; `--size` sets any other.
- **Caption speech** to timed SRT or VTT from Whisper, reusing the installed AssetForge speech runtime
  read-only — readable cues (≤ 42 chars × 2 lines by default, split at sentence ends, commas and pauses),
  or word-timed shorts-style captions with `--words --max-chars 20 --lines 1`.
- **Burn captions in** (`burn`, or `--captions` on reframe/export) with libass — `shorts`, `classic` and
  `boxed` looks, or an `.ass` file's own styling.
- **Thumbnails** — the most representative frame (or one at `--at`), crop-filled to any size.
- **Make titles, lower thirds and motion graphics from HTML** through HyperFrames: `compose` writes a
  starter page, `check` gates it (missing files, cut-off text, platform safe areas, contrast, dead
  stretches), `snapshot` shows frames without rendering, `render` makes the MP4, or a transparent MOV or
  WebM. One page is a template: `--variables` fills in new text. A picture that did not load fails the
  render instead of leaving a hole. How to write a page: [`docs/COMPOSITIONS.md`](docs/COMPOSITIONS.md).
- **Fetch source footage** from an http(s) URL into a folder you name, through yt-dlp (one video per
  playlist URL unless `--playlist`; `--max-height`).
- Every command speaks the same contract: one JSON document on stdout (usage errors included), plain
  errors on stderr, stable exit codes, argument-list subprocesses only — never shell strings. Outputs
  land atomically; an output path that is the input is refused.

## Demo frames

![Opening title card with the Video-Forge name and tagline](docs/presentation/title-card.png)

*Opening frame — the composition's title card.*

![Feature lines appearing in time order: reframe and captions](docs/presentation/features-building.png)

*Mid-demo — feature lines reveal in timeline order.*

![Final frame with the complete feature list over the title](docs/presentation/hero.png)

*Final frame — the full stack. This video is the `render` command's own output, committed
under `docs/presentation/demo.mp4` as living proof of the HTML-to-MP4 path.*

## Quick start

```powershell
.\Install.ps1                    # stages .venv in this folder (stdlib only, no network)
.\videoforge.cmd doctor --json   # provider checks; exit 5 means FFmpeg is missing
```

```text
videoforge info clip.mp4 --json
videoforge inspect clip.mp4 --sheet sheet.png --json            # freezes, black, stutter, cuts, silence + timed frames
videoforge export clip.mp4 short.mp4 --preset shorts --json     # 9:16 + loudness, measured before/after
videoforge captions clip.mp4 clip.srt --words --max-chars 20 --lines 1 --json   # shorts-style cues
videoforge export clip.mp4 short.mp4 --start 0:12 --end 0:41 --focus 0.3 --captions clip.srt --json
videoforge thumbnail clip.mp4 thumb.jpg --size 1280x720 --json
videoforge compose ./title --title "Hello" --json                # starter HTML page
videoforge check ./title --json                                  # exit 5 lists what to fix
videoforge render ./title ./title.mp4 --json                     # HTML composition → MP4
```

Or from a clone: `python -m pip install .` then `videoforge doctor --json`, or run
uninstalled with `PYTHONPATH=src python -m videoforge doctor --json`.

## Commands

| Command | What it does |
| --- | --- |
| `videoforge plan "<task>" --json` | Rank the commands that fit a plain-language request, each with a concrete next command |
| `videoforge capabilities [NAME] [--full] --json` | Every command (one line each), one command's arguments, or everything |
| `videoforge doctor --json` | Provider checks by cause; exit 5 when the required FFmpeg/ffprobe is missing |
| `videoforge providers --json` | Each external tool: version, path, and a `use` line |
| `videoforge info SRC --json` | Stored and displayed size, rotation, SAR, fps, duration, codecs, audio |
| `videoforge inspect SRC [--sheet OUT.png\|.jpg] [--tiles N] [--start T --end T] --json` | What happens over time, measured, and a timed contact sheet |
| `videoforge loudness SRC [--target -14] [--start T --end T] --json` | Integrated LUFS / LRA / true peak via FFmpeg `loudnorm` analysis |
| `videoforge reframe SRC OUT --aspect 9:16\|16:9\|1:1\|4:5 [--fit crop\|pad\|blur] [--focus X[,Y]] [--size WxH] [--start --end] [--captions FILE] --json` | Shape to a platform frame |
| `videoforge export SRC OUT --preset shorts\|reels\|tiktok\|youtube\|instagram-feed [--size WxH] [--lufs] [--fit] [--focus] [--start --end] [--captions FILE] --json` | Shape + two-pass loudness, measured before and after |
| `videoforge burn SRC CAPTIONS OUT [--style shorts\|classic\|boxed] [--font-size N] --json` | Burn SRT/VTT/ASS captions into the picture |
| `videoforge thumbnail SRC OUT.png\|.jpg [--at T] [--size WxH] --json` | One still: representative or timed frame |
| `videoforge captions SRC OUT.srt [--format srt\|vtt] [--words] [--max-chars 42] [--lines 2] [--language en] --json` | Timed captions via AssetForge's Whisper runtime, read-only |
| `videoforge compose DIR [--size WxH] [--duration S] [--fps N] [--title T] [--subtitle T] --json` | Write a starter HTML composition; needs no provider |
| `videoforge check PROJECT [--strict] [--at T,T] --json` | Gate a composition; exit 5 on FAIL, each finding with its element, second and fix |
| `videoforge snapshot PROJECT OUTDIR [--frames N] [--at T,T] --json` | Stills and one labelled sheet, without rendering |
| `videoforge render PROJECT OUT.mp4\|.mov\|.webm [--quality draft\|standard\|high] [--fps N] [--variables JSON\|FILE] [--start T --end T] [--allow-missing] --json` | Render a composition (HyperFrames); MOV and WebM keep transparency |
| `videoforge fetch URL OUTDIR [--playlist] [--max-height N] --json` | Download source footage with yt-dlp (exit 4 when absent) |

Times are seconds or `[hh:]mm:ss[.ms]`. `--crf` (default 18) sets x264 quality on every encode.

## Contract

- One JSON document on stdout per command, usage errors included (compact when piped).
  A failure prints `{"error": {"message", "code", "kind", "hint"?}, "fix", "next"}` on
  stdout, `next` being the exact command to run next; the plain line also goes to stderr
  unless `--json` was given.
- Agents start with `videoforge plan "<task>" --json` and `videoforge capabilities --json`;
  the full agent runbook is [`AGENTS.md`](AGENTS.md), the release path
  [`docs/RELEASE.md`](docs/RELEASE.md).
- Exit codes: `0` ok, `2` usage, `3` input missing, `4` provider unavailable,
  `5` doctor or check FAIL, `6` run failure.
- FFmpeg-command output is H.264 yuv420p MP4 (or MOV) with `+faststart` (plays in browsers and
  platform players); every dimension is even. Outputs are written to a temporary sibling and moved
  into place only on success.
- Python 3.11+, standard library only. The forge itself has no third-party Python
  dependencies — FFmpeg, yt-dlp, Node, HyperFrames and the Whisper runtime are external
  providers it detects and calls, never installs.

## Providers

| Provider | Needed for | Detection |
| --- | --- | --- |
| FFmpeg + ffprobe (libass for burn-in) | every media command | `FFMPEG_EXE` / `FFPROBE_EXE`, else beside ffmpeg / PATH |
| yt-dlp | `fetch` only | `YTDLP_EXE`, else PATH — not installed by this forge |
| Whisper (AssetForge speech runtime) | `captions` | AssetForge's speech-runtime interpreter + smoke-test marker, read-only |
| HyperFrames | `check`, `snapshot`, `render` | `HYPERFRAMES_EXE`, else PATH — not installed by this forge; needs Node ≥22.19 + FFmpeg |
| Node.js | HyperFrames' npm entry point | `NODE_EXE`, else PATH |

A missing optional provider is reported with its install hint; a job that needs it exits
4 instead of silently changing method. A set `*_EXE` variable is a decision: only that file
is probed, and a wrong path makes the provider unavailable. See
`docs/UPSTREAM-EVALUATIONS.md` for the candidate evidence behind these choices.

## Out of scope (by design)

- Asset-video: loops, retimes, timecode, frames — AssetForge (`assetforge video`).
- Generating footage, voices, music or images — comfy-forge / AssetForge audio recipes.
- Editing inside a live editor (Premiere, DaVinci, Blender VSE) — this forge shells out
  to FFmpeg with argument lists only; recipes never run shell strings or arbitrary scripts.
- Uploading/publishing anywhere. `fetch` downloads *to* a folder you name; nothing here posts.

## Status

All media and provider commands are implemented and verified against generated clips (including rotated,
anamorphic, HDR, silent and audio-only sources), a real 49-second spoken clip (segment and word timings),
real HTML-composition checks, snapshots and renders, and a real URL fetch (end to end at 0.2.0; the hardened yt-dlp
argument list is unit-tested). CI runs on
Ubuntu (Python 3.11 and 3.14) and Windows (3.14). Release history lives in
[`CHANGELOG.md`](CHANGELOG.md); progress and known gaps in [`STATE.md`](STATE.md);
policy choices in [`DECISIONS.md`](DECISIONS.md).
