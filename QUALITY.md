# Quality assessment

How good the current version really is, scored from evidence. "Done" means the
tasks are finished; this file says whether the result is good. Re-assess after
every release or any change that touches what is scored here.

Version: 0.2.1
Commit: d139cae77c48
Date: 2026-12-06
Assessor: Hermes agent (Tinsel Alpha), fresh cmd/run/seen checks on the 0.2.1 tree 2026-12-06, not the builder's memory
Verdict: usable-with-gaps
Bar: a stranger-ready public release — documented commands, CI green on the exact tagged SHA, a downloadable hash-verified zip, and README media that renders where it is viewed

| Dimension | Score | Evidence |
|---|---|---|
| Works as asked (every requested feature, end to end) | 4 | cmd: unittest 22 OK (2 gated skips), check_versions agree 0.2.1, doctor PASS exit 0, --version prints videoforge 0.2.1; RealRun tests exercised the FFmpeg commands on a generated clip today |
| Output quality (look, feel, sound, craft against the bar) | 3 | seen: frame 50 extracted from docs/presentation/demo.gif is legible and uncropped; cmd: ffprobe shows GIF 640x360/108 frames/9 s against the 1280x720 MP4 — the GIF is a deliberate downscale, softer than the MP4 |
| Robustness (errors, edge cases, bad input, other mods/apps) | 3 | cmd: unit tests cover the exit 3/4 paths today; run: doctor PASS with optional providers WARNING, not FAIL; but the real-Whisper and real-HyperFrames tests skipped (gated/absent in this shell) |
| Code and data health (structure, no dead or copied leftovers) | 4 | cmd: git diff v0.2.0..HEAD shows no runtime diff apart from version strings; gallery audit counted 707 files/1,675,403 bytes with no executable code and no src/scripts/tests reference to reference/; all tracked JSON parses |
| Install, docs and packaging (a stranger can use it) | 4 | cmd: every relative README link resolves locally and the GitHub demo/README URLs returned HTTP 200; compare: installer and packaging unchanged from 0.2.0, whose release zip was downloaded back today and hash-matched (77a1dc98…bc8); git archive exclude of reference/ listed cleanly |
| Evidence (what was really run or seen, not assumed) | 4 | cmd: gate, doctor, version agreement, JSON parse, ffprobe, link checks, gallery counts/license read and zip-listing checks were all run fresh on this tree for 0.2.1; seen: one extracted GIF frame |

Scores: 1 broken, 2 works in part, 3 works with clear gaps, 4 good with small
gaps, 5 matches the bar. A 4 or 5 needs evidence from running, seeing or
comparing the result, not from reading the code. The verdict can be no better
than the lowest score allows.

## Weakest points
- The README GIF is a 640x360 downscale: readable, but visibly softer than the downloadable MP4, and only one mid-demo frame was inspected this session.
- The gated real-Whisper `captions` and real HyperFrames `render` paths were not re-run for 0.2.1 (runtime is byte-identical to the 0.2.0-proven tree, but that proof is not fresh).

## Not checked
- Captions/render on long or multi-speaker footage; fetch against YouTube/extractor sites (prior proofs are short clips and a direct-media URL).
- Code-scanning alerts (NOT_CONFIGURED; enabling needs a token scope this session lacks) and the social-preview image.

## Next to raise the score
- Prove captions + render on one real longer clip and inspect the output; that closes the robustness/output gaps that cap this assessment at usable-with-gaps.
