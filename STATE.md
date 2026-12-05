# State

- **Version:** 0.1.0
- **Milestone:** 0.1.0: created as AssetForge's editorial-video sibling after the 2026-12-05 candidate sweep
- **Active task:** none (V-07 candidates are backlog, see PLAN.md)
- **Current revision:** `v0.1.0` = `7bb4ab2`, HEAD adds the state/evidence commit
- **Last known-good:** tag `v0.1.0` (`7bb4ab2`); local Git only, no remote
- **Build/run:** gate `python -m unittest discover -s tests`; `videoforge doctor --json`; installer `Install.ps1`; launcher `videoforge.cmd`. Logs: none kept — every command prints one JSON document.

## Completed

- 0.1.0 (2026-12-05): created from scratch as a local-Git repo (no remote, not published). Boundary decision with AssetForge recorded in both `DECISIONS.md` files and AssetForge's `docs/VIDEO.md`: AssetForge keeps asset-video (loops, retimes, timecode, frames); Video-Forge finishes clips for viewers. Candidate evidence: AssetForge `docs/UPSTREAM-EVALUATIONS.md` 2026-12-05 sweep (16 projects: 6 direct + 10 editorial), condensed in this forge's `docs/UPSTREAM-EVALUATIONS.md`.
- Commands: `doctor`, `providers`, `info`, `loudness`, `reframe` (crop/pad to 9:16/16:9/1:1), `export` (shorts/reels/youtube presets, loudness measured before/after), `fetch` (yt-dlp ingest, exit 4 when absent — the state on this machine at creation; verified by test). Stdlib only, Python 3.11+, H.264 yuv420p +faststart output.
- Providers are detected read-only (FFmpeg required; yt-dlp/Node/Whisper-runtime/HyperFrames optional). The Whisper runtime is AssetForge's — detected via its marker, never modified or rebuilt here.
- Evidence: `python -m unittest discover -s tests` → 12 tests OK (~2.4 s) with real FFmpeg 9.1 runs on a generated testsrc2+sine clip: info, loudness measurement, reframe crop 1080x1920, reframe pad 1080x1080, export shorts with after-loudness within 3 LU of -14, CLI missing-input exit 3, fetch-without-yt-dlp exit 4, doctor status. `Install.ps1` staged `.venv` and `videoforge.cmd doctor --json` via PowerShell returned PASS exit 0 (V-05). Tagged `v0.1.0` at `7bb4ab2`. Not yet run: any real-footage export, HyperFrames (candidate only).

## Next action

V-07 candidates in order: captions from Whisper timings (runtime already
installed via AssetForge), HyperFrames smoke render, shorts/talking-head recipe notes.
Do not create a GitHub remote until the operator asks.
