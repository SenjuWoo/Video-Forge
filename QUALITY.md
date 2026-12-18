# Quality assessment

How good the current version really is, scored from evidence. "Done" means the
tasks are finished; this file says whether the result is good. Re-assess after
every release or any change that touches what is scored here.

Version: 0.3.6
Commit: 26c9bed
Date: 2026-12-18
Assessor: Claude Code Opus 5.5 (owner session, pin release); 0.3.6 changes dependency pins and the main-only prompt gallery README, no runtime code: full gate @ 26c9bed `python -W error::DeprecationWarning -m unittest discover -s tests` 72 tests OK (1 env-gated skip: real Whisper; HyperframesRealTest ran on 0.10.49), check_versions 0.3.6, ruff 0.17.8 clean, Install.ps1 (5.1) exit 0, doctor PASS
Verdict: usable-with-gaps
Bar: a stranger-ready editorial finishing CLI for agents: correct framing on real-world sources (phone rotation, anamorphic), honest platform loudness, readable captions, a contract that never breaks (JSON on every path, a runnable next command on every error), CI green on the tagged SHA, a hash-verified release zip built by the release path

| Dimension | Score | Evidence |
|---|---|---|
| Works as asked (every requested feature, end to end) | 4 | cmd: python -W error::DeprecationWarning -m unittest discover -s tests @ 26c9bed: 72 tests OK (1 env-gated skip: real Whisper; real HyperFrames ran); cmd: plan routing table and capabilities --full pass; run: HyperframesRealTest OK and videoforge render --quality draft exit 0 on HyperFrames 0.10.49 (1280x720 30 fps H.264, 2026-12-18); run: videoforge fetch of a 127 KB CC0 WebM on yt-dlp 2026.12.12 exit 0, file probed 640x480 VP9; real Whisper last passed at 0.3.1, media code unchanged since |
| Output quality (look, feel, sound, craft against the bar) | 4 | cmd: suite asserts geometry by relative SSIM (rotated, anamorphic), two-pass loudness within 1 LU, 48 kHz audio, burned captions in sync under --start; seen: contact sheets and burned frames at 0.3.0/0.3.1; seen: the HyperFrames 0.10.49 render's frame at 2 s (title placed and coloured as authored, progress bar at 2/3 width); no media code changed since 0.3.3 |
| Robustness (errors, edge cases, bad input, other mods/apps) | 4 | cmd: usage errors under --json are one envelope, exit 2, stderr empty, `next` names the subcommand and runs exit 0 (tested for three cases); cmd: same-file output refused, silent/audio-only/cover-art inputs, option-like fetch URLs refused, missing ffprobe/ffmpeg via bogus *_EXE; run: PATH launcher from a folder holding a fake `videoforge` package still runs the real one (-P) |
| Code and data health (structure, no dead or copied leftovers) | 4 | cmd: uvx ruff@0.17.8 check src tests scripts forge_mcp.py exit 0 (CI pins the same); cmd: check_versions 0.3.6; cmd: upstream_watch validate . (7 upstreams valid); file: plan routes live in one table beside the parser, the stamped duplicate contract block is gone from AGENTS.md |
| Install, docs and packaging (a stranger can use it) | 4 | run: powershell.exe -NoProfile -ExecutionPolicy Bypass -File Install.ps1 (PSModulePath cleared) exit 0 @ 26c9bed, venv from the base interpreter, PATH videoforge 0.3.6, doctor PASS (hyperframes WARNING: not installed machine-wide); cmd: git archive of HEAD with the release prefix: 49 entries, no reference/, every file AGENTS/README/CLAUDE/RELEASE name present (tests/test_repo.py); cmd: forge_mcp.py --check ok, 13 commands |
| Evidence (what was really run or seen, not assumed) | 4 | cmd: gate on 26c9bed locally (unittest 72 OK, 1 env-gated skip: real Whisper; check_versions 0.3.6; ruff 0.17.8); run: HyperFrames 0.10.49 render through the forge (exit 0, frame at 2 s seen) and HyperframesRealTest OK; run: yt-dlp 2026.12.12 network fetch through the forge (2026-12-17); file: vendored prompt gallery compared with the upstream tarball at dcceee1701 (707 files, byte-identical); run: Install.ps1 under 5.1 exit 0 @ 26c9bed, PATH videoforge 0.3.6, doctor PASS; run: ci 8/8 and codeql green on 4e57721 (26c9bed + this record), open alerts Dependabot 0 / code scanning 0 / secret scanning 0; run: v0.3.6 (annotated) asset downloaded back, sha256sum -c OK, byte-identical to the local git archive, 50 entries, no reference/; run: Install.ps1 from the tag exit 0, PATH videoforge 0.3.6, doctor PASS; not run: real Whisper at 0.3.6 |

Scores: 1 broken, 2 works in part, 3 works with clear gaps, 4 good with small
gaps, 5 matches the bar. A 4 or 5 needs evidence from running, seeing or
comparing the result, not from reading the code. The verdict can be no better
than the lowest score allows.

## Weakest points
- `plan` is keyword routing: an ambiguous request ("add subtitles to my video") ties `burn` and `captions`.
- Caption cue shaping is greedy: a sentence that barely overflows leaves a one-word cue.

## Not checked
- Real Whisper captions at 0.3.6 (AssetForge's speech runtime is AssetForge's and may be rebuilding).
- Long or multi-speaker footage for captions; HDR/10-bit or VFR phone footage through export; macOS/Linux install (CI covers Ubuntu tests, not Install.ps1).

## Next to raise the score
- Re-run the gated real Whisper test (PLAN VF-27).
