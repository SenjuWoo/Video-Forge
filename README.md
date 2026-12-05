# Video-Forge

Finishes a video clip for people to watch — reframe to a platform shape, loudness to a
platform target, the platform export, timed captions, and HTML-composition renders —
through FFmpeg and detected providers, with one JSON document per
command. It is the editorial sibling of [AssetForge](https://github.com/SenjuWoo/AssetForge):
AssetForge owns *asset* video (seamless loops, exact-length retimes, a timecode strip,
frames for atlases) whose output feeds game engines and wallpaper scenes; Video-Forge owns
finishing footage for viewers. The two share providers by detection (FFmpeg, and
AssetForge's Whisper speech runtime read-only); neither copies the other's code or installs.

## Commands

```text
videoforge doctor --json           provider checks by cause; exit 5 when FFmpeg is missing
videoforge providers --json        each external tool: version, path, and a `use` line
videoforge info SRC --json         size, fps, duration, codec, pixel format, audio
videoforge loudness SRC [--target -14] --json
                                   integrated LUFS / LRA / true peak (ffmpeg loudnorm analysis)
videoforge reframe SRC OUT --aspect 9:16|16:9|1:1 [--fit crop|pad] [--size WxH] --json
videoforge export SRC OUT --preset shorts|reels|youtube --json
                                   canonical shape (centre-crop) + loudness normalised to -14 LUFS,
                                   measured before and after in the report
videoforge fetch URL OUTDIR --json download source footage with yt-dlp (exit 4 when absent)
videoforge captions SRC OUT.srt [--format srt|vtt] [--language en] --json
                                   timed captions via AssetForge's Whisper runtime (read-only;
                                   exit 4 with the `assetforge audio-setup speech` hint when absent)
videoforge render PROJECT OUT.mp4 [--quality draft|standard|high] --json
                                   render an HTML composition (HyperFrames) to MP4 (exit 4 when absent)
```

Exit codes: `0` ok, `2` usage, `3` input missing, `4` provider unavailable, `5` doctor
FAIL, `6` run failure. FFmpeg-command output is H.264 yuv420p MP4 with `+faststart` (plays in browsers
and platform players); every dimension is even. Python 3.11+, standard library only — the forge
itself has no third-party Python dependencies; FFmpeg, yt-dlp, Node, HyperFrames and the Whisper
runtime are external providers it detects and calls.

## Providers

| Provider | Needed for | Detection |
| --- | --- | --- |
| FFmpeg (+ ffprobe beside it) | every media command except `captions`/`render` provider gates | `FFMPEG_EXE`, else PATH |
| yt-dlp | `fetch` only | `YTDLP_EXE`, else PATH — not installed by this forge |
| Whisper (AssetForge speech runtime) | `captions` | `~/.assetforge/audio/envs/speech` interpreter + smoke-test marker, read-only |
| HyperFrames | `render` only | `HYPERFRAMES_EXE`, else PATH — not installed by this forge; needs Node ≥22.19 + FFmpeg |
| Node.js | HyperFrames' npm entry point | `NODE_EXE`, else PATH |

A missing optional provider is reported with its install hint; a job that needs it exits
4 instead of silently changing method. See `docs/UPSTREAM-EVALUATIONS.md` for the
candidate evidence behind these choices (including why Rapier, Vite, transformers.js and
pmndrs/postprocessing belong to neither forge).

## Install

```powershell
.\Install.ps1            # stages .venv in this folder (stdlib only, no network)
.\videoforge.cmd doctor --json
```

Or from a clone: `python -m pip install .` then `videoforge doctor --json`, or run
uninstalled with `PYTHONPATH=src python -m videoforge doctor --json`.

## Out of scope (by design)

- Asset-video: loops, retimes, timecode, frames — AssetForge (`assetforge video`).
- Generating footage, voices, music or images — comfy-forge / AssetForge audio recipes.
- Editing inside a live editor (Premiere, DaVinci, Blender VSE) — this forge shells out
  to FFmpeg with argument lists only; recipes never run shell strings or arbitrary scripts.
- Uploading/publishing anywhere. `fetch` downloads *to* a folder you name; nothing here posts.

## Status

0.2.0 (2026-12-05): doctor/providers/info/loudness/reframe/export/fetch/captions/render,
verified against a generated FFmpeg test clip, a real spoken clip, a real URL fetch and a
minimal HyperFrames composition. See `STATE.md` for done/next.
