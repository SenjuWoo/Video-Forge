# Quality assessment

How good the current version really is, scored from evidence. "Done" means the
tasks are finished; this file says whether the result is good. Re-assess after
every release or any change that touches what is scored here.

Version: 0.4.0
Commit: fc14843add69
Date: 2026-12-22
Assessor: claude-opus-5-6, fresh-agent pass: real clips built with FFmpeg (HLG, PQ, 4K, held, black, 15-in-30 and 24-in-60 fps, sparse-keyframe TS) run through the changed commands
Verdict: usable-with-gaps
Bar: a stranger-ready editorial finishing CLI for agents: correct framing on real-world sources (phone rotation, anamorphic), honest platform loudness, readable captions, a contract that never breaks (JSON on every path, a runnable next command on every error), CI green on the tagged SHA, a hash-verified release zip built by the release path

| Dimension | Score | Evidence |
|---|---|---|
| Works as asked (every requested feature, end to end) | 4 | cmd: python -W error::DeprecationWarning -m unittest discover -s tests: 80 OK, 2 env-gated skips (real Whisper; the real HyperFrames test ran in the build pass, not on the last test-only change); run: inspect on 10 clips named the planted freeze, black, silence, cuts and repeats at the right second and nothing on clean ones; run: HyperFrames 0.10.63 render exit 0; real Whisper last passed at 0.3.1 |
| Output quality (look, feel, sound, craft against the bar) | 4 | seen: HLG export before and after beside the SDR source (grey and flat, then matching); cmd: grey ramp through the HDR conversion exact up to 155/235; cmd: suite holds geometry, two-pass loudness within 1 LU, caption sync; run: a 4K source exports to youtube at 3840x2160 |
| Robustness (errors, edge cases, bad input, other mods/apps) | 4 | cmd: usage errors under --json are one envelope with a next line that runs; same-file output, silent, audio-only, cover-art, sparse-keyframe TS and option-like URL cases tested; not tested: variable-frame-rate phone clips, Dolby Vision, films over an hour through inspect |
| Code and data health (structure, no dead or copied leftovers) | 4 | cmd: ruff 0.17.8 clean, check_versions 0.4.0, upstream_watch validate . (7 valid); each new test fails when its behaviour is broken (14 mutations run) |
| Install, docs and packaging (a stranger can use it) | 4 | cmd: tests/test_repo.py builds the release archive and finds every file the docs name; run: Install.ps1 (5.1) and doctor on this tree: exit 0, PATH videoforge 0.4.0, PASS (hyperframes not installed machine-wide); the 0.4.0 release zip is not built yet |
| Evidence (what was really run or seen, not assumed) | 4 | run: everything above on this machine on 2026-12-22; not run: real Whisper, a network fetch (last 2026-12-17), CI on the trimmed matrix, macOS |

Scores: 1 broken, 2 works in part, 3 works with clear gaps, 4 good with small
gaps, 5 matches the bar. A 4 or 5 needs evidence from running, seeing or
comparing the result, not from reading the code. The verdict can be no better
than the lowest score allows.

## Weakest points
- `inspect` judges change by the picture's mean, so a cursor blinking on a still screen can read as frozen.
- `plan` is keyword routing.

## Not checked
- Real Whisper captions since 0.3.1 (AssetForge's speech runtime is AssetForge's and may be rebuilding).
- Real phone footage: the HDR proof uses synthetic HLG and PQ clips.
- macOS/Linux install (CI covers the Ubuntu tests, not Install.ps1).

## Next to raise the score
- Re-run the gated real Whisper test (PLAN VF-27) and one real HLG phone clip.
