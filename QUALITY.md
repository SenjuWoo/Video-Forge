# Quality assessment

How good the current version really is, scored from evidence. "Done" means the
tasks are finished; this file says whether the result is good. Re-assess after
every release or any change that touches what is scored here.

Version: 0.3.2
Commit: c37e3dc
Date: 2026-12-08
Assessor: Claude Code Opus 5.5 (audit + upgrade session) plus an independent Sonnet verifier (first pass FAIL: 3 defects - installer rollback rename race, burned captions drifting under --start, silent export at 44.1 kHz - all fixed with a regression test each; second verifier pass on 0410c4d PASS, 8 rollbacks clean, captions at source time on reframe/export/MOV/blur/pad; a post-release probe then found --start on sparse-keyframe MPEG-TS writing audio-only output with exit 0, fixed in 0.3.1 with a regression test that fails on the old code)
Verdict: usable-with-gaps
Bar: a stranger-ready editorial finishing CLI for agents — correct framing on real-world sources (phone rotation, anamorphic), honest platform loudness, readable captions, a contract that never breaks (JSON on every path), CI green on the tagged SHA, hash-verified release zip

| Dimension | Score | Evidence |
|---|---|---|
| Works as asked (every requested feature, end to end) | 4 | cmd: unittest 55 OK (2 env-gated skips), gated real tests CaptionsRealTest + HyperframesRealTest OK on 3003f9a (98.8 s) and again on 0410c4d (73.2 s), ruff clean, check_versions 0.3.0; run: real Whisper captions on a 48.7 s spoken clip, segment (14 cues, last cue ends 48.76 s) and word mode (41 cues, max 20 chars) exit 0; run: HyperFrames 0.10.25 render via npm shim exit 0 (1920x1080 10 s H.264); run: export/reframe/burn/thumbnail/blur/focus/trim on generated clips |
| Output quality (look, feel, sound, craft against the bar) | 4 | seen: contact sheet — rotated clip now keeps the whole displayed frame (SSIM 0.966 vs reference, was 0.414), anamorphic pad shows 2.37:1 picture, blur fill, left focus crop, shorts-style and boxed burned captions legible; cmd: two-pass export -21.75 -> -14.05 LUFS, normalization linear, TP -10.04, 48 kHz |
| Robustness (errors, edge cases, bad input, other mods/apps) | 4 | cmd: same-file output refused (source bytes unchanged), silent track valid JSON + export warning, audio-only and cover-art inputs, fetch option injection refused, usage/internal errors JSON, missing ffprobe/yt-dlp/ffmpeg via bogus *_EXE all exercised in the suite; run: MPEG-TS and MP4 sources with non-zero container start time (4.48 s / 7.28 s) through reframe --start --captions, export --start --end, thumbnail --at: video kept, cue B on screen at source 2.68 s (frame viewed); not checked: real long multi-speaker footage, real-network fetch this release |
| Code and data health (structure, no dead or copied leftovers) | 4 | cmd: ruff (E,F,W,B,UP,SIM) clean; dead hyperframes reason branch, duplicate version helper and unused providers.get removed; one geometry path (shape_filter) shared by reframe/export/thumbnail |
| Install, docs and packaging (a stranger can use it) | 4 | run: Install.ps1 build, -Rollback swap twice, launcher fallback without .venv (old launcher reproduced ModuleNotFoundError); cmd: git archive with export-ignore lists 0 reference/ entries; README/AGENTS/CHANGELOG list every new flag |
| Evidence (what was really run or seen, not assumed) | 4 | run: everything above was run this session; cmd: CI 8/8 green on 448ae15 (0.3.0) (Windows+Ubuntu x Py 3.11-3.14; the e302014 run exposed a too-tight absolute SSIM bar on Ubuntu, replaced by a relative oracle); cmd: v0.3.0 release zip downloaded back, sha256sum -c OK, byte-identical; run: Install.ps1 + doctor PASS 0.3.0; cmd: independent verifier PASS on 0410c4d; cmd: unittest 56 OK (2 gated skips) @ 78a2ce8; cmd: CI 8/8 green on 78a2ce8 (0.3.1), v0.3.1 zip downloaded back byte-identical, doctor PASS 0.3.1; not checked: real network fetch (download not re-authorized, argv unit-tested) |

Scores: 1 broken, 2 works in part, 3 works with clear gaps, 4 good with small
gaps, 5 matches the bar. A 4 or 5 needs evidence from running, seeing or
comparing the result, not from reading the code. The verdict can be no better
than the lowest score allows.

## Weakest points
- Real-network `fetch` was not re-run for 0.3.0; its new argument list (--, --no-playlist, --ffmpeg-location, -f) is proven only by a unit test that captures the argv.
- Caption cue shaping is greedy: a sentence that barely overflows leaves a one-word cue ("Test."); readable, not elegant.

## Not checked
- Long or multi-speaker footage for captions; HDR/10-bit or VFR phone footage through export; macOS/Linux install (CI covers Ubuntu tests, not Install.ps1).
- Code-scanning alerts (NOT_CONFIGURED on the repo; needs admin:repo_hook).

## Next to raise the score
- Run `fetch` on one small CC0 URL and a real phone clip (rotation + VFR) through `export --captions`, and inspect the frames.
