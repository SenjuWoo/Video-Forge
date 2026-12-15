# Quality assessment

How good the current version really is, scored from evidence. "Done" means the
tasks are finished; this file says whether the result is good. Re-assess after
every release or any change that touches what is scored here.

Version: 0.3.3
Commit: df300bb
Date: 2026-12-15
Assessor: Claude Code Opus 5.5 (fleet build pass, owner session); no independent verifier on this commit yet
Verdict: usable-with-gaps
Bar: a stranger-ready editorial finishing CLI for agents: correct framing on real-world sources (phone rotation, anamorphic), honest platform loudness, readable captions, a contract that never breaks (JSON on every path, a runnable next command on every error), CI green on the tagged SHA, a hash-verified release zip built by the release path

| Dimension | Score | Evidence |
|---|---|---|
| Works as asked (every requested feature, end to end) | 4 | cmd: python -m unittest discover -s tests @ df300bb exit 0 (2 env-gated skips: real Whisper, real HyperFrames); cmd: plan routing table (8 requests to export/burn/captions/fetch/thumbnail/render/reframe) and capabilities --full with no empty help pass; run: real Whisper captions and a HyperFrames render passed at 0.3.1 (0410c4d), media code unchanged since |
| Output quality (look, feel, sound, craft against the bar) | 4 | cmd: suite asserts geometry by relative SSIM (rotated, anamorphic), two-pass loudness within 1 LU, 48 kHz audio, burned captions in sync under --start; seen: contact sheets and burned frames at 0.3.0/0.3.1; no media code changed in 0.3.3, frames not re-viewed this pass |
| Robustness (errors, edge cases, bad input, other mods/apps) | 4 | cmd: usage errors under --json are one envelope, exit 2, stderr empty, `next` names the subcommand and runs exit 0 (tested for three cases); cmd: same-file output refused, silent/audio-only/cover-art inputs, option-like fetch URLs refused, missing ffprobe/ffmpeg via bogus *_EXE; run: PATH launcher from a folder holding a fake `videoforge` package still runs the real one (-P) |
| Code and data health (structure, no dead or copied leftovers) | 4 | cmd: uvx ruff@0.17.6 check src tests scripts forge_mcp.py exit 0; cmd: check_versions 0.3.3; file: plan routes live in one table beside the parser, the stamped duplicate contract block is gone from AGENTS.md |
| Install, docs and packaging (a stranger can use it) | 4 | run: powershell.exe -NoProfile -ExecutionPolicy Bypass -File Install.ps1 (PSModulePath cleared) exit 0, venv from the base interpreter, doctor PASS 0.3.3; cmd: git archive of HEAD with the release prefix: 49 entries, no reference/, every file AGENTS/README/CLAUDE/RELEASE name present (tests/test_repo.py); cmd: forge_mcp.py --check ok, 13 commands |
| Evidence (what was really run or seen, not assumed) | 3 | cmd: everything above ran on this commit locally; not yet: CI and CodeQL on this SHA (not pushed), release download-back, real Whisper/HyperFrames/network fetch at 0.3.3 |

Scores: 1 broken, 2 works in part, 3 works with clear gaps, 4 good with small
gaps, 5 matches the bar. A 4 or 5 needs evidence from running, seeing or
comparing the result, not from reading the code. The verdict can be no better
than the lowest score allows.

## Weakest points
- CI and CodeQL have not run on this commit; the new Windows installer leg and the CodeQL workflow are proven only locally until the release stage pushes.
- Real-network `fetch` was last run at 0.2.0; its argument list is proven only by a unit test that captures the argv.
- `plan` is keyword routing: an ambiguous request ("add subtitles to my video") ties `burn` and `captions`.
- Caption cue shaping is greedy: a sentence that barely overflows leaves a one-word cue.

## Not checked
- Real Whisper captions and a HyperFrames render at 0.3.3 (AssetForge's speech runtime may be rebuilding; HyperFrames is not installed machine-wide).
- Long or multi-speaker footage for captions; HDR/10-bit or VFR phone footage through export; macOS/Linux install (CI covers Ubuntu tests, not Install.ps1).
- Code-scanning alerts (first CodeQL analysis happens on push).

## Next to raise the score
- Push, get CI + CodeQL green on the exact SHA, publish through docs/RELEASE.md and verify the download (PLAN VF-R1); then re-run the gated real tests (VF-27) and one CC0 fetch (VF-26).
