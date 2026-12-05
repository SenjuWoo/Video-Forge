# Plan

Created 2026-12-05 from the candidate sweep in AssetForge's
`docs/UPSTREAM-EVALUATIONS.md` (2026-12-05 section). One row per task; a task is
complete only when its Verify passes and the Evidence cell records it.

| ID | Task | Status | Depends on | Verify | Evidence |
| --- | --- | --- | --- | --- | --- |
| V-01 | Decide the AssetForge/Video-Forge boundary and record it on both sides | complete | — | `file:DECISIONS.md` | AssetForge DECISIONS 2026-12-05 + Video-Forge DECISIONS 0.1.0; AssetForge `docs/VIDEO.md` scope note |
| V-02 | Evaluate all 16 candidates (6 direct + 10 editorial) with licence/upstream/machine evidence | complete | V-01 | `file:docs/UPSTREAM-EVALUATIONS.md` (AssetForge) | 2026-12-05 sweep: meshoptimizer/Playwright/Whisper already integrated via existing providers; Rapier/postprocessing/transformers.js/Vite rejected for AssetForge; MotionClone rejected (no licence); rest Video-Forge candidates/references |
| V-03 | Scaffold Video-Forge: stdlib CLI, providers, media, installer, ownership | complete | V-01 | `cmd:videoforge doctor --json` | exit 0 on this machine (FFmpeg 9.1 found; yt-dlp/hyperframes reported unavailable with hints) |
| V-04 | Prove media commands on a generated clip (info, loudness, reframe crop+pad, export shorts, missing-input exit 3, fetch-without-yt-dlp exit 4) | complete | V-03 | `cmd:python -m unittest discover -s tests` | `cmd:python -m unittest discover -s tests @ 7bb4ab2 exit=0` (12 tests OK, real FFmpeg runs) |
| V-05 | Install via Install.ps1 and smoke the launcher | complete | V-04 | `cmd:videoforge.cmd doctor --json` | Install.ps1 exit 0; PowerShell `videoforge.cmd doctor --json` status PASS exit 0 |
| V-06 | Register the forge in the machine maps (PROJECTS.md row; companion registry on next bundle run) | complete | V-05 | `file:PROJECTS.md` | PROJECTS.md Video-Forge row added; `companion_registry.py --verify` skips the forge by design until it has a GitHub repo URL (`repo must be https://...`, got None) — PATH-name registration follows publication, not before; `app_paths.py --fix` ran clean, bundle tree untouched |
| V-07 | Next candidates by value: captions from Whisper timings; HyperFrames smoke render; Claude Shorts/Ghost-Editor recipe notes | complete | V-04 | `file:docs/UPSTREAM-EVALUATIONS.md` | Decisions recorded 2026-12-05: captions shipped (V-08), HyperFrames adopted behind `render` (V-10); shorts/ghost-editor remain reference-only (no dependency) |
| V-08 | Captions: `videoforge captions SRC OUT.srt [--format srt|vtt]` on AssetForge's speech runtime read-only (whisper-large-v3-turbo worker with chunk timestamps; exit 4 + `assetforge audio-setup speech` hint when absent; shared `gpu.lock`) | complete | V-07 | `cmd:python -m unittest discover -s tests` + real spoken clip | Unit gate green (pure SRT/VTT formatting, exit 3/4 paths; real-Whisper test gated on `VIDEO_FORGE_SPEECH_WAV`). Real proof: TTS clip made with AssetForge `audio-voice` (kokoro) muxed to MP4, then `captions` exit 0 returned the exact spoken text in 3 timed segments (0.00–5.58 s, worker 23.3 s); VTT pass exit 0 |
| V-09 | yt-dlp as a machine tool (winget 2026.11.23, SAFE-TOOLS verdict recorded) + prove `fetch` on one small real URL; code stays optional (test skips when absent) | complete | V-07 | `cmd:videoforge fetch <small real URL> <outdir> --json` | exit 0, downloaded 1,128,375-byte H.264 960×540 5.055 s clip (MDN CC0 sample), probed with ffprobe + `videoforge info`. One earlier URL 403'd (host hotlink protection); the proving URL is recorded in STATE.md |
| V-10 | HyperFrames smoke from a scratch folder outside the repo (npm `hyperframes@0.10.15`): lint + render a minimal composition to MP4, probe + visually verify a frame, measure dependency weight; adopt behind `render` only on a clean pass | complete | V-07 | `cmd:videoforge render <project> <out> --quality draft --json` | Smoke: lint 0 errors (1 structural warning), render ~12 s → 14,465-byte 1280×720 3.0 s H.264 MP4, extracted frame visually shows the authored title text. Weight: npm tree 113 MB/75 pkgs, headless-Chrome cache ~290 MB on first render. Adopted as optional detected provider (Node entry point, telemetry opted out); decision + numbers in DECISIONS.md / docs/UPSTREAM-EVALUATIONS.md |
| V-11 | CI (`.github/workflows/ci.yml` adapted from AssetForge: windows+ubuntu, Python 3.11–3.14, version-agreement check) + version bump 0.2.0 in VERSION/pyproject/__init__/CHANGELOG | complete | V-08, V-09, V-10 | `cmd:python scripts/check_versions.py` + CI run on the pushed SHA | `check_versions.py` exit 0 locally; CI green 8/8 on `a834a87e` (run 47561864423) after fixing one broken-pipe flake in the Windows FFmpeg step, and on later SHAs |
| V-12 | Publish: create public GitHub repo SenjuWoo/Video-Forge (MIT), wait for CI green on the exact pushed SHA, query security alerts (zero open), tag v0.2.0, release zip via `git archive` + SHA256SUMS, download assets back and verify hashes/tag-sha; then register (companion repo URL, PROJECTS.md row, `videoforge` answers by name) | complete | V-11 | `cmd:gh release view v0.2.0` + asset hash check | Repo created public; tag `v0.2.0` → `fbc643f5…` (CI run 47564549745 green 8/8); release assets `Video-Forge-0.2.0.zip` (369,815 bytes, sha256 `77a1dc98…bc8`) + `SHA256SUMS` downloaded back and hash-verified. Dependabot/secret-scanning = 0 open; code scanning NOT_CONFIGURED (needs `admin:repo_hook`; operator directed release) — see STATE.md. Registration: companion repo URL + `release_zip` kind fix, registry `INSTALLED_UNVERIFIED`, `videoforge` by name PASS, PROJECTS.md row updated |

## Decisions

- Editorial video is its own forge; AssetForge keeps asset-video. See `DECISIONS.md`.
- No new dependency enters AssetForge from the sweep; Video-Forge 0.1.0 adds no
  third-party runtime either (FFmpeg is an external provider, as in AssetForge).

## Assumptions

- This machine's FFmpeg 9.1 and loudnorm behaviour are the reference; CI runtimes may
  differ in loudness numbers (tests assert with tolerance, not exact LUFS).

## Risks

- `loudnorm` single-pass is dynamic normalization; loud passages can pump. The
  before/after measurement in `export` exposes this instead of hiding it; a two-pass
  linear mode is the upgrade path if a real clip shows it matters.
- HyperFrames/Claude-Shorts/Ghost-Editor are candidates, not commitments; V-07 gates
  each on a smoke run in this forge, with its own licence re-check.
