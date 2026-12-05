# Changelog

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
