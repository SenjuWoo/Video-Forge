# Decisions

Policy choices that outlive one release. Newest first.

## 2026-12-05 — post-0.2.0 (main, unreleased)

- **The awesome-opus5-5-videos prompt gallery is vendored as reference
  material** under `reference/opus5-5-videos/` (MIT, yihui-dev; its licence
  file travels with it; commit `cb7d3c3`). The 703 prompts are HTML/Canvas/
  SVG/Three.js animation recipes — the same medium `render` turns into MP4 —
  so an agent authoring a composition can study proven prompts in-repo. It
  is never executed, imported or installed; whether it ships in a release
  zip is an open packaging decision recorded in STATE.md (a `git archive`
  release would include it as-is).
- **README demo presentation:** GitHub does not play repo-committed MP4s
  inline, so the demo is embedded as an animated GIF
  (`docs/presentation/demo.gif`, commits `27a93bf`/`87464df`) with the MP4
  kept in-repo for download.

## 2026-12-05 — 0.2.0

- **`captions` ships on AssetForge's Whisper runtime, read-only.** Video-Forge detects
  the installed speech runtime (interpreter + marker) and runs its own worker
  (`captions_worker.py`) inside that interpreter to get chunk timestamps — AssetForge's
  worker returns text only, and captions are timings. No second runtime is ever built;
  absent runtime → exit 4 with the `assetforge audio-setup speech` hint. Caption runs
  take the shared `gpu.lock` beside the runtime so they never share the GPU with an
  AssetForge audio job.
- **HyperFrames is adopted as an optional detected provider behind `render`.** Smoke
  evidence (2026-12-05, scratch folder outside the repo, never vendored):
  `hyperframes@0.10.15` via npm (75 packages, 113 MB tree) rendered a minimal authored
  composition (1280×720, 3 s, one timed text clip) to a 14,465-byte H.264 MP4 in ~12 s;
  lint 0 errors; the extracted frame was visually verified. First render downloads
  headless Chrome (~290 MB cache) — that weight sits with the provider the user chose
  to install, while the forge itself stays stdlib-only, which is the "few dependencies"
  bar. The npm `.cmd` shim is never launched; the CLI's `bin/hyperframes.mjs` entry is
  run through Node. Telemetry opt-out (`HYPERFRAMES_NO_TELEMETRY=1`) is passed to the
  child unless the user set it. Revisit if a future HyperFrames version breaks the
  entry-point layout or the render CLI contract.
- **yt-dlp stays optional in code.** It was installed on the authoring machine as a
  machine tool (winget, 2026.11.23) and `fetch` proven end-to-end, but nothing in the
  forge installs it; absent → exit 4 with the hint, as at 0.1.0.
- **Published to GitHub at 0.2.0** (MIT, the repo's existing licence). Earlier
  "local Git only" posture superseded by the operator's publishing instruction.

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
