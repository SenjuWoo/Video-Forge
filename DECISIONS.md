# Decisions

Policy choices that outlive one release. Newest first.

## 2026-12-05 — 0.1.0

- **Editorial video is a separate forge from AssetForge.** AssetForge keeps asset-video
  (loops, retimes, timecode, frames); Video-Forge finishes clips for viewers (reframe,
  loudness, platform exports, ingest). The split is by output, recorded on both sides
  (AssetForge `DECISIONS.md` / `docs/VIDEO.md`). The forges share providers by detection
  only — no shared code copy, no shared installs.
- **Same CLI contract as AssetForge.** One JSON document on stdout, exit codes
  0/2/3/4/5/6, a set provider variable is a decision, providers are detected and called
  never installed. An agent that knows one forge's surface knows the other's.
- **Standard library only, Python 3.11+.** No Pillow, no numpy: probing and finishing go
  through FFmpeg/ffprobe, which is the one required provider.
- **H.264 yuv420p +faststart output, even dimensions.** The portable intersection every
  platform player accepts; loudness single-pass `loudnorm` to the preset target, verified
  by measuring the output again and reporting before/after.
- **yt-dlp is an optional detected provider, never installed by this forge.** `fetch`
  exits 4 with the install hint when it is absent (the state on this machine at 0.1.0).
- **Local Git only until publication is requested.** No remote exists yet; finishing the
  code does not authorize creating one.
