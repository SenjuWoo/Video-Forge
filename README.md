# Video-Forge

> Editorial video finishing for coding agents — reframe, loudness, platform exports,
> timed captions and HTML-to-MP4 renders, one JSON document per command.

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

- **Probe** any clip — size, fps, duration, codec, pixel format, audio — before you touch it.
- **Reframe** to 9:16, 16:9 or 1:1 by centre-crop or pad, at canonical platform sizes or an explicit even `WxH`.
- **Measure and fix loudness** — integrated LUFS / LRA / true peak, and single-pass `loudnorm`
  normalisation reported with the **before and after** numbers in the same JSON document.
- **Export platform presets** (`shorts` / `reels` / `youtube`): canonical shape plus loudness to −14 LUFS.
- **Caption speech** to timed SRT or VTT from Whisper chunk timestamps, reusing the installed
  AssetForge speech runtime read-only — no second model runtime is ever built.
- **Render HTML compositions to MP4** through HyperFrames (timed HTML/CSS/JS scenes → deterministic video).
- **Fetch source footage** from a URL into a folder you name, through yt-dlp.
- Every command speaks the same contract: one JSON document on stdout, plain errors on stderr,
  stable exit codes, argument-list subprocesses only — never shell strings.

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
videoforge export clip.mp4 short.mp4 --preset shorts --json     # 9:16 + loudness, measured before/after
videoforge captions clip.mp4 clip.srt --json                    # timed SRT from speech
videoforge render ./my-composition ./title.mp4 --json           # HTML composition → MP4
```

Or from a clone: `python -m pip install .` then `videoforge doctor --json`, or run
uninstalled with `PYTHONPATH=src python -m videoforge doctor --json`.

## Commands

| Command | What it does |
| --- | --- |
| `videoforge doctor --json` | Provider checks by cause; exit 5 when the required FFmpeg is missing |
| `videoforge providers --json` | Each external tool: version, path, and a `use` line |
| `videoforge info SRC --json` | Size, fps, duration, codec, pixel format, audio presence |
| `videoforge loudness SRC [--target -14] --json` | Integrated LUFS / LRA / true peak via FFmpeg `loudnorm` analysis |
| `videoforge reframe SRC OUT --aspect 9:16\|16:9\|1:1 [--fit crop\|pad] [--size WxH] --json` | Crop or pad to a platform shape |
| `videoforge export SRC OUT --preset shorts\|reels\|youtube --json` | Canonical shape + loudness to −14 LUFS, measured before and after |
| `videoforge fetch URL OUTDIR --json` | Download source footage with yt-dlp (exit 4 when absent) |
| `videoforge captions SRC OUT.srt [--format srt\|vtt] [--language en] --json` | Timed captions via AssetForge's Whisper runtime, read-only |
| `videoforge render PROJECT OUT.mp4 [--quality draft\|standard\|high] --json` | Render an HTML composition (HyperFrames) to MP4 |

## Contract

- One JSON document on stdout per command. A failure prints
  `{"error": {"message", "code", "kind"}}` on stdout and the plain line on stderr.
- Exit codes: `0` ok, `2` usage, `3` input missing, `4` provider unavailable,
  `5` doctor FAIL, `6` run failure.
- FFmpeg-command output is H.264 yuv420p MP4 with `+faststart` (plays in browsers and
  platform players); every dimension is even.
- Python 3.11+, standard library only. The forge itself has no third-party Python
  dependencies — FFmpeg, yt-dlp, Node, HyperFrames and the Whisper runtime are external
  providers it detects and calls, never installs.

## Providers

| Provider | Needed for | Detection |
| --- | --- | --- |
| FFmpeg (+ ffprobe beside it) | every media command | `FFMPEG_EXE`, else PATH |
| yt-dlp | `fetch` only | `YTDLP_EXE`, else PATH — not installed by this forge |
| Whisper (AssetForge speech runtime) | `captions` | AssetForge's speech-runtime interpreter + smoke-test marker, read-only |
| HyperFrames | `render` only | `HYPERFRAMES_EXE`, else PATH — not installed by this forge; needs Node ≥22.19 + FFmpeg |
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

All nine commands are implemented and verified against generated clips, a real spoken
clip, a real URL fetch and a real HTML-composition render (the demo above). CI runs on
Windows and Ubuntu across Python 3.11–3.14. Release history lives in
[`CHANGELOG.md`](CHANGELOG.md); progress and known gaps in [`STATE.md`](STATE.md);
policy choices in [`DECISIONS.md`](DECISIONS.md).
