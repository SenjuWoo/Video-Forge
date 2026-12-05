# State

- **Version:** 0.2.0 (candidate; publish in progress, see Next action)
- **Milestone:** 0.2.0 adds captions (AssetForge Whisper runtime, read-only) and
  HTML-to-MP4 render (HyperFrames, optional provider), proves fetch end-to-end,
  and publishes the forge to GitHub
- **Active task:** V-11/V-12 (CI + publish + register)
- **Current revision:** based on `403fc8e` (0.1.0 evidence commit); 0.2.0 changes
  are in the working tree pending the release commit
- **Last known-good:** tag `v0.1.0` (`7bb4ab2`)
- **Build/run:** gate `python -m unittest discover -s tests`; versions
  `python scripts/check_versions.py`; `videoforge doctor --json`; installer
  `Install.ps1`; launcher `videoforge.cmd`. Logs: none kept — every command
  prints one JSON document.

## Completed

- Baseline re-verified 2026-12-05 at `403fc8e`: `videoforge doctor --json`
  exit 0 (FFmpeg PASS; yt-dlp/HyperFrames then absent, Whisper runtime present);
  full gate 12 tests OK exit 0.
- **Captions (0.2.0):** `videoforge captions SRC OUT.srt [--format srt|vtt]
  [--language en]` — FFmpeg extracts 16 kHz mono, Video-Forge's own
  `captions_worker.py` runs inside AssetForge's speech runtime interpreter
  (whisper-large-v3-turbo, chunk timestamps), shared `gpu.lock` taken; absent
  runtime exits 4 with hint `assetforge audio-setup speech`; never builds a
  second runtime. Real proof: a spoken clip generated locally with AssetForge
  `audio-voice` (kokoro TTS, exit 0) muxed to MP4, then `captions` exit 0 →
  exact transcript in 3 segments (00:00:00,000–00:00:05,580), VTT pass exit 0.
  Unit tests cover formatting and the exit 3/4 paths without the GPU runtime;
  the real-Whisper test runs only when `VIDEO_FORGE_SPEECH_WAV` names a clip.
- **yt-dlp (machine tool):** installed via winget (`yt-dlp.yt-dlp` 2026.11.23,
  SAFE-TOOLS verdict recorded; forge code unchanged and still optional).
  `fetch` proven end-to-end exit 0 on MDN's CC0 sample
  (`interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4`):
  downloaded 1,128,375 bytes, H.264 960×540, 5.055 s, probed by ffprobe and
  `videoforge info`. (An earlier candidate URL returned HTTP 403 from its host
  and was replaced — the exit 6 path behaved correctly.)
- **HyperFrames smoke + `render` (0.2.0):** from a scratch folder outside the
  repo, `hyperframes@0.10.15` (npm, 75 packages, 113 MB tree) linted a minimal
  authored composition clean (0 errors) and rendered it in ~12 s to a
  14,465-byte 1280×720 30 fps 3.0 s H.264 MP4; an extracted frame was visually
  verified to show the authored title. First-render headless-Chrome cache
  ~290 MB sits with the provider. Adopted as an optional detected provider
  behind `videoforge render PROJECT OUT.mp4` (HYPERFRAMES_EXE decision;
  npm `.cmd` shim never launched — its Node entry point is run directly;
  telemetry opted out for the child unless user-set). Proven end-to-end:
  `render ... --quality draft --json` exit 0 with probe fields in the report.
- **Docs/decisions:** DECISIONS.md 0.2.0 entry; UPSTREAM-EVALUATIONS rows for
  HyperFrames (adopted), yt-dlp (installed/proven), Whisper (captions);
  README/CHANGELOG updated; PLAN rows V-07–V-10 complete.
- **NOT_TESTED:** captions/render on long or multi-speaker footage (proofs are
  single short clips); HyperFrames compositions beyond the minimal authored
  smoke (no media/animation assets exercised); `fetch` against YouTube or
  other extractor sites (proof used a direct-media URL); AGENTS.md refresh for
  the new commands (host write-protection blocked that edit this session —
  README/DECISIONS/code docstrings carry it).
- **Release gate open:** CI converged green on the pushed SHA (8/8 matrix jobs,
  run recorded in the final evidence commit); Dependabot and secret-scanning
  alerts verified zero open. Code scanning, however, has never run on this
  repo (default setup `not-configured`; enabling it needs the `admin:repo_hook`
  token scope, which the current `gh` token lacks), so its alert query is
  unknown, not zero. The `v0.2.0` tag/release wait on the operator's choice:
  add the scope (then default setup is enabled via API and the first scan is
  awaited), accept code-scanning as NOT_CONFIGURED for this release, or add an
  advanced CodeQL workflow.

- 0.1.0 (2026-12-05): created from scratch as a local-Git repo (no remote, not published). Boundary decision with AssetForge recorded in both `DECISIONS.md` files and AssetForge's `docs/VIDEO.md`: AssetForge keeps asset-video (loops, retimes, timecode, frames); Video-Forge finishes clips for viewers. Candidate evidence: AssetForge `docs/UPSTREAM-EVALUATIONS.md` 2026-12-05 sweep (16 projects: 6 direct + 10 editorial), condensed in this forge's `docs/UPSTREAM-EVALUATIONS.md`.
- Commands: `doctor`, `providers`, `info`, `loudness`, `reframe` (crop/pad to 9:16/16:9/1:1), `export` (shorts/reels/youtube presets, loudness measured before/after), `fetch` (yt-dlp ingest, exit 4 when absent — the state on this machine at creation; verified by test). Stdlib only, Python 3.11+, H.264 yuv420p +faststart output.
- Providers are detected read-only (FFmpeg required; yt-dlp/Node/Whisper-runtime/HyperFrames optional). The Whisper runtime is AssetForge's — detected via its marker, never modified or rebuilt here.
- Evidence: `python -m unittest discover -s tests` → 12 tests OK (~2.4 s) with real FFmpeg 9.1 runs on a generated testsrc2+sine clip: info, loudness measurement, reframe crop 1080x1920, reframe pad 1080x1080, export shorts with after-loudness within 3 LU of -14, CLI missing-input exit 3, fetch-without-yt-dlp exit 4, doctor status. `Install.ps1` staged `.venv` and `videoforge.cmd doctor --json` via PowerShell returned PASS exit 0 (V-05). Tagged `v0.1.0` at `7bb4ab2`. Not yet run: any real-footage export, HyperFrames (candidate only).

## Next action

V-11/V-12 remaining: clear the code-scanning gate (see Release gate open
above — operator's choice), then converge CI on the exact HEAD SHA, tag
`v0.2.0`, build the release zip (`git archive`) + SHA256SUMS, `gh release
create`, download assets back and verify hashes and tag-sha, and record the
release evidence (run ids, sha, asset hashes) in a final STATE commit.
