# Quality assessment

How good the current version really is, scored from evidence. "Done" means the
tasks are finished; this file says whether the result is good. Re-assess after
every release or any change that touches what is scored here.

Version: 0.5.1
Commit: bba11e23d50a
Date: 2026-12-29
Assessor: claude-opus-5-6, build pass on a PC at 100 % CPU, plus an independent verifier pass (Sonnet) on 3abd3d4: FAIL with nine findings, all fixed in 7be067c with tests that failed before
Verdict: usable-with-gaps
Bar: a stranger-ready editorial finishing CLI for agents: correct framing on real-world sources (phone rotation, anamorphic), honest platform loudness, readable captions, a contract that never breaks (JSON on every path, a runnable next command on every error), CI green on the tagged SHA, a hash-verified release zip built by the release path

| Dimension | Score | Evidence |
|---|---|---|
| Colours, fetch and long exports (0.5.1) | 4 | run: red as RGB and GIF, green as untagged SD and red as full-range MJPEG through `reframe`: BT.709 values within 1 of the target and all four colour tags set, where 0.5.0 wrote `unknown`; cmd: new tests for the fetch arguments and a file that is not there. Not checked: a real YouTube download on this version. |
| Works as asked (every requested feature, end to end) | 4 | cmd: 95 tests OK, the 2 env-gated ones run for real (Whisper on a spoken clip; HyperFrames 0.10.63 compose, check --strict, snapshot, render); run: on a full CPU the gated HyperFrames test, 14 s at 60 fps (840 frames, no gap or repeat), WebM and ProRes with alpha; run: compose and check over the MCP bridge; run: title over footage with its sound kept, GSAP page with music, transparent WebM with template text |
| Output quality (look, feel, sound, craft against the bar) | 4 | seen: starter page in 9:16 and 16:9 as snapshots, title over footage as an inspect sheet; run: default starter passes check --strict in 9:16, 16:9 and 1:1, inspect finds nothing frozen; HDR, geometry and loudness as measured for 0.4.0 (code unchanged, suite green) |
| Robustness (errors, edge cases, bad input, other mods/apps) | 4 | run: missing image, undeclared variable, empty folder, low contrast each answer with their own exit code and next step; run: a render that stood still for 11 minutes on a full CPU now finishes in 137 s; run: no process left and stills already in the folder kept; not tested: very long compositions, variable-frame-rate phone clips, Dolby Vision |
| Code and data health (structure, no dead or copied leftovers) | 4 | cmd: ruff 0.17.8 clean, check_versions 0.5.0, upstream_watch validate . (7 valid) |
| Install, docs and packaging (a stranger can use it) | 4 | cmd: tests/test_repo.py builds the release archive and finds every file the docs name; run: Install.ps1 (5.1), PATH videoforge 0.5.0, doctor PASS with all five providers; run: the published zip downloaded, hash OK, `check --strict` PASS from the extracted copy; the page rules in docs/COMPOSITIONS.md for footage, sound, CSS and GSAP motion, templates and transparency were rendered here; `data-media-start` and `@font-face` files were not |
| Evidence (what was really run or seen, not assumed) | 4 | run: everything above on this machine on 2026-12-23; not run: a network fetch (last 2026-12-17), macOS, HyperFrames on Linux |

Scores: 1 broken, 2 works in part, 3 works with clear gaps, 4 good with small
gaps, 5 matches the bar. A 4 or 5 needs evidence from running, seeing or
comparing the result, not from reading the code. The verdict can be no better
than the lowest score allows.

## Weakest points
- `inspect` judges change by the picture's mean, so a thin moving bar or a cursor on a still screen reads as frozen.
- `plan` is keyword routing: "make a title card from html" ranks render before compose.
- Findings from `check` are HyperFrames' own words and sometimes name its skill files.

## Not checked
- Real phone footage: the HDR proof uses synthetic HLG and PQ clips.
- Render speed on an idle PC: every timing here was taken under full load.
- macOS/Linux install (CI covers the Ubuntu tests, not Install.ps1) and HyperFrames there.

## Next to raise the score
- One real HLG phone clip with a title over it, compose to export.
