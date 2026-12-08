# State

Current truth only. Release history: `CHANGELOG.md` + git tags. Open work: `PLAN.md`.

- **Goal:** editorial video finishing for coding agents — probe, reframe, loudness,
  platform exports, captions (timed + burned in), thumbnails, HTML-to-MP4 renders,
  yt-dlp ingest — one JSON document per command, stdlib-only Python 3.11+.
- **Version:** 0.3.1, tag `v0.3.1` on `78a2ce8` (2026-12-08). Previous: `v0.3.0` (`448ae15`).
  Public repo https://github.com/SenjuWoo/Video-Forge (MIT).
- **Last known-good:** `v0.3.1` @ `78a2ce8`: CI 8/8 green (Windows+Ubuntu × Py 3.11–3.14),
  release zip SHA256 `e7c3f007…8350`, downloaded back byte-identical, installed, doctor PASS.
  Fallback `v0.3.0`.

## Map

```text
src/videoforge/cli.py          argparse (usage errors → JSON), dispatch, error contract
src/videoforge/media.py        probe/info, loudness (two-pass), shape_filter (crop/pad/blur,
                               in-graph geometry), _encode (atomic, mapped), reframe, export,
                               burn, thumbnail, fetch, render_project
src/videoforge/captions.py     Whisper runtime orchestration, gpu.lock, cue shaping, SRT/VTT
src/videoforge/captions_worker.py   runs INSIDE AssetForge's speech runtime (never imports us)
src/videoforge/providers.py    provider records (parallel doctor), path-only hot-path resolvers
tests/test_videoforge.py       54 tests; lavfi fixtures (rotated, anamorphic, silent, audio-only)
scripts/check_versions.py      VERSION / pyproject / __init__ / CHANGELOG agreement
Install.ps1, videoforge.cmd    repo-local .venv (+ .venv.prev rollback), launcher
reference/opus5-5-videos/      MIT prompt gallery for render compositions (main only, export-ignore)
```

## Commands

```text
gate      python -m unittest discover -s tests
versions  python scripts/check_versions.py
lint      uvx ruff@0.17.6 check src tests scripts      (CI pins the same)
doctor    videoforge doctor --json
install   powershell -File Install.ps1   [-Rollback | -Uninstall]
real Whisper   set VIDEO_FORGE_SPEECH_WAV=<spoken clip>  (CaptionsRealTest)
real render    set VIDEO_FORGE_HYPER_PROJECT=<project> + HYPERFRAMES_EXE  (HyperframesRealTest)
release zip    TZ=UTC git archive --format=zip --prefix=Video-Forge-X.Y.Z/ vX.Y.Z   (reference/ is export-ignore)
```

Logs: none kept — every command prints one JSON document; `VIDEOFORGE_DEBUG=1` adds a
traceback to an `internal_error`.

## Machine facts (2026-12-08)

FFmpeg 9.1 full build (libass present), yt-dlp 2026.12.06 (winget), Node v26.14.0,
AssetForge speech runtime (transformers 4.57.3, torch 2.9.1+cu128, CUDA). HyperFrames is
not installed machine-wide; 0.10.25 was smoke-installed in a scratch folder only.

## Dead ends / traps

- `hyperframes init` installs six skills into every agent skill folder (36 folders + a
  `.agents/.skill-lock.json` on this machine, 2026-12-08; moved to a scratch quarantine).
  Write compositions by hand.
- Backroom MCP `backroom_stop` reported both servers down while both `llama-server`
  processes kept 10 GB of VRAM; they had to be stopped by PID (field report filed).
- Machine load swings timing numbers by 5–10× (a doctor run measured 2.0 s and 16.7 s in
  the same hour); compare before/after interleaved in one process, never across runs.
- Absolute SSIM bars between two encodes break across FFmpeg builds (Ubuntu 0.9693 vs local
  0.9713 against 0.97). Compare relatively: the frame must sit closer to the expected
  reference than to the wrong one.
- FFmpeg input seek (`-ss` before `-i`) on MPEG-TS with sparse keyframes can decode no
  video and still exit 0. `_encode` checks for a video stream and retries with output-side
  seek (filters then see source time, so the caption setpts wrap is skipped).
- Code scanning is NOT_CONFIGURED on the repo (enabling needs `admin:repo_hook`); its
  alert count is unknown, not zero.

## Handoff

0.3.1 shipped: https://github.com/SenjuWoo/Video-Forge/releases/tag/v0.3.1 (fix for --start on
sparse-keyframe MPEG-TS found by the post-0.3.0 re-verify). All rows in PLAN.md (VF-01…VF-25)
carry evidence. NOT RUN: a real network `fetch` (argv
unit-tested; last live proof 0.2.0); HyperFrames is not installed machine-wide (render
proven with a scratch install of 0.10.25). Quarantined HyperFrames skills are in the
session scratchpad `hf-skill-quarantine` (delete or restore at the owner's call).

## Next action

After 0.3.0 ships: nothing pending in code. Candidates if asked — speaker-aware
captions, silence trimming for talking heads, a POSIX installer script.
