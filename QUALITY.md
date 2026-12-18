# Quality assessment

How good the current version really is, scored from evidence. "Done" means the
tasks are finished; this file says whether the result is good. Re-assess after
every release or any change that touches what is scored here.

Version: 0.3.5
Commit: a4f4a60
Date: 2026-12-18
Assessor: Claude Code Opus 5.5 (owner session, agent-guidance release); 0.3.5 changes AGENTS.md and a repository test only, no runtime code: `tests.test_repo` + `tests.test_agent_contract` 16 OK, `check_versions` 0.3.5, ruff 0.17.8 clean; the full suite runs in CI. Scores carry the 0.3.4 evidence below
Verdict: usable-with-gaps
Bar: a stranger-ready editorial finishing CLI for agents: correct framing on real-world sources (phone rotation, anamorphic), honest platform loudness, readable captions, a contract that never breaks (JSON on every path, a runnable next command on every error), CI green on the tagged SHA, a hash-verified release zip built by the release path

| Dimension | Score | Evidence |
|---|---|---|
| Works as asked (every requested feature, end to end) | 4 | cmd: python -W error::DeprecationWarning -m unittest discover -s tests @ 63c3b96: 72 tests OK (2 env-gated skips: real Whisper, real HyperFrames); cmd: plan routing table and capabilities --full pass; run: HyperframesRealTest OK and videoforge render --quality draft exit 0 on HyperFrames 0.10.46 (1280x720 30 fps H.264); run: videoforge fetch of a 127 KB CC0 WebM on yt-dlp 2026.12.12 exit 0, file probed 640x480 VP9; real Whisper last passed at 0.3.1, media code unchanged since |
| Output quality (look, feel, sound, craft against the bar) | 4 | cmd: suite asserts geometry by relative SSIM (rotated, anamorphic), two-pass loudness within 1 LU, 48 kHz audio, burned captions in sync under --start; seen: contact sheets and burned frames at 0.3.0/0.3.1; seen: the HyperFrames 0.10.46 render's frame at 2 s (title text placed and coloured as authored); no media code changed since 0.3.3 |
| Robustness (errors, edge cases, bad input, other mods/apps) | 4 | cmd: usage errors under --json are one envelope, exit 2, stderr empty, `next` names the subcommand and runs exit 0 (tested for three cases); cmd: same-file output refused, silent/audio-only/cover-art inputs, option-like fetch URLs refused, missing ffprobe/ffmpeg via bogus *_EXE; run: PATH launcher from a folder holding a fake `videoforge` package still runs the real one (-P) |
| Code and data health (structure, no dead or copied leftovers) | 4 | cmd: uvx ruff@0.17.8 check src tests scripts forge_mcp.py exit 0 (CI pins the same); cmd: check_versions 0.3.4; cmd: upstream_watch validate . (7 upstreams valid); file: plan routes live in one table beside the parser, the stamped duplicate contract block is gone from AGENTS.md |
| Install, docs and packaging (a stranger can use it) | 4 | run: powershell.exe -NoProfile -ExecutionPolicy Bypass -File Install.ps1 (PSModulePath cleared) exit 0 @ 63c3b96, venv from the base interpreter, PATH videoforge 0.3.4, doctor PASS (hyperframes WARNING: not installed machine-wide); cmd: git archive of HEAD with the release prefix: 49 entries, no reference/, every file AGENTS/README/CLAUDE/RELEASE name present (tests/test_repo.py); cmd: forge_mcp.py --check ok, 13 commands |
| Evidence (what was really run or seen, not assumed) | 4 | cmd: gate on 63c3b96 locally (unittest 72 OK, 2 env-gated skips; check_versions 0.3.4; ruff 0.17.8; JSON contracts parse); run: HyperFrames 0.10.46 render and yt-dlp 2026.12.12 network fetch through the forge; file: vendored prompt gallery compared with upstream main 92aee2f586 (707 files, byte-identical); run: Install.ps1 under 5.1 exit 0, doctor PASS; run: ci 8/8 and codeql green on bd5450e (63c3b96 + this record), open alerts Dependabot 0 / code scanning 0 / secret scanning 0; run: v0.3.4 (annotated) asset downloaded back, sha256sum -c OK, byte-identical to the local git archive, 50 entries, no reference/; run: Install.ps1 from the tag exit 0, PATH videoforge 0.3.4, doctor PASS; not run: real Whisper at 0.3.4 |

Scores: 1 broken, 2 works in part, 3 works with clear gaps, 4 good with small
gaps, 5 matches the bar. A 4 or 5 needs evidence from running, seeing or
comparing the result, not from reading the code. The verdict can be no better
than the lowest score allows.

## Weakest points
- `plan` is keyword routing: an ambiguous request ("add subtitles to my video") ties `burn` and `captions`.
- Caption cue shaping is greedy: a sentence that barely overflows leaves a one-word cue.

## Not checked
- Real Whisper captions at 0.3.4 (AssetForge's speech runtime is AssetForge's and may be rebuilding).
- Long or multi-speaker footage for captions; HDR/10-bit or VFR phone footage through export; macOS/Linux install (CI covers Ubuntu tests, not Install.ps1).

## Next to raise the score
- Re-run the gated real Whisper test (PLAN VF-27).
