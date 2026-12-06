# Changelog

## 0.2.1 — 2026-12-06

Presentation-only patch on 0.2.0: no runtime code changed.

### Changed

- Public presentation: the README demo is now also embedded as an animated
  GIF (`docs/presentation/demo.gif`), because GitHub does not play
  repo-committed MP4 files inline; the MP4 remains in the repo for download.
- Reference material: the MIT awesome-opus5-5-videos prompt gallery is
  vendored under `reference/opus5-5-videos/` (licence retained) as
  inspiration for HTML `render` compositions. It is not runtime code and
  not a dependency, and it is excluded from the release zip (main only).

## 0.2.0 — 2026-12-05

### New

- `videoforge captions SRC OUT.srt [--format srt|vtt] [--language en]`: timed
  captions from Whisper speech-to-text, reusing AssetForge's installed speech
  runtime read-only (whisper-large-v3-turbo; detected through the
  `whisper-runtime` provider, exit 4 with the `assetforge audio-setup speech`
  hint when absent — Video-Forge never builds a second runtime). FFmpeg
  extracts the soundtrack at 16 kHz mono; chunk timestamps become the caption
  cues.
- `videoforge render PROJECT OUT.mp4 [--quality draft|standard|high]`: renders
  an HTML composition project (HyperFrames) to MP4. HyperFrames is an optional
  detected provider (HYPERFRAMES_EXE is a decision, probed alone): the forge
  installs none of it, and the first render's headless-Chrome download is the
  provider's own. Usage telemetry is opted out for the child process unless
  the user already set HYPERFRAMES_NO_TELEMETRY.
- `fetch` (from 0.1.0) is now proven end-to-end against a real URL on a
  machine with yt-dlp installed; it stays optional in code (exit 4 when
  absent).

### Changed

- Provider detection: `HYPERFRAMES_EXE` joins `FFMPEG_EXE`/`YTDLP_EXE`/
  `NODE_EXE` as a set-var-is-a-decision variable. HyperFrames itself is run
  through its Node entry point, never through a shell.
- CI on GitHub Actions (Windows + Ubuntu, Python 3.11–3.14) with a
  version-agreement check covering VERSION, pyproject.toml, the package
  version and this changelog.
- Public presentation: the README's demo video is itself a `render` output
  (an HTML title composition finished to MP4), with extracted frames as the
  gallery stills.

Standard library only; Python 3.11+. Output remains H.264 yuv420p MP4 with
`+faststart` and even dimensions for the FFmpeg commands.

## 0.1.0 — 2026-12-05

First release. Created as the editorial-video sibling of AssetForge after the 2026-12-05
candidate sweep recorded in AssetForge's `docs/UPSTREAM-EVALUATIONS.md`: the editorial
tools on that list (captions/reframe/loudness platform finishing, HTML-to-MP4, shorts
pipelines, source ingest) are a different product from AssetForge's asset-video, so they
get their own forge instead of bloating it.

### New

- `videoforge doctor` / `providers`: read-only detection of FFmpeg (required), yt-dlp,
  Node, AssetForge's Whisper speech runtime (read-only reuse), and HyperFrames (candidate,
  detected only). A set `FFMPEG_EXE`/`YTDLP_EXE`/`NODE_EXE` is a decision: probed alone,
  reported when wrong.
- `videoforge info`: size, fps, duration, codec, pixel format, audio presence via ffprobe.
- `videoforge loudness`: integrated LUFS, loudness range and true peak via FFmpeg's
  `loudnorm` analysis pass, with the predicted output for a target (default -14 LUFS).
- `videoforge reframe`: crop or pad to 9:16 / 16:9 / 1:1 at the canonical size
  (1080x1920 / 1920x1080 / 1080x1080), or an explicit even `WxH`.
- `videoforge export`: platform presets `shorts` / `reels` / `youtube` — canonical shape
  centre-crop plus single-pass loudness normalisation to -14 LUFS, measured before and
  after in the JSON report.
- `videoforge fetch`: yt-dlp ingest of source footage into a named folder; exit 4 with an
  install hint when yt-dlp is absent (the state on the authoring machine at 0.1.0).

Output is H.264 yuv420p MP4 with `+faststart`, even dimensions throughout. Standard
library only; Python 3.11+. Local Git only — no remote, not published.
