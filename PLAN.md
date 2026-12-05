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
| V-07 | Next candidates by value: captions from Whisper timings; HyperFrames smoke render; Claude Shorts/Ghost-Editor recipe notes | pending | V-04 | `file:docs/UPSTREAM-EVALUATIONS.md` | decision recorded per candidate before any adoption |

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
