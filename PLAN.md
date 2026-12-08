# Plan

Live table: pending/active rows only. Completed rows leave at their release's
evidence step (CHANGELOG + git are the archive). 0.1.0–0.2.1 rows (V-01…V-12)
shipped; see CHANGELOG.md and git history.

## 0.3.0 — full audit + upgrade (2026-12-08)

Ranked by cost to the operator: broken/untrue → fragile → slow → untidy, then features.

| ID | Task | Status | Depends on | Verify | Evidence |
| --- | --- | --- | --- | --- | --- |
| VF-01 | Output that resolves to the source destroys the source; failed encode leaves a partial/clobbered OUT. Guard same-file (exit 2) + encode to a temp sibling, `os.replace` on success | complete | - | cmd:python -m unittest discover -s tests | cmd:python -m unittest discover -s tests @ c2f5a37 exit=0 (test_output_that_is_the_input_is_refused, AtomicOutputTest); repro: source bytes unchanged |
| VF-02 | Rotated (phone) footage cropped from stored dims, not displayed dims → wrong framing. Compute crop/pad inside the filtergraph (post-autorotate `iw/ih`); `info` reports display size + rotation | complete | - | cmd:python -m unittest discover -s tests | cmd:unittest @ c2f5a37 exit=0 (test_reframe_rotated_uses_the_displayed_frame); SSIM 0.414 -> 0.966, frame viewed |
| VF-03 | Anamorphic (SAR≠1) sources distorted by reframe/export. Normalise SAR in-graph before shaping | complete | VF-02 | cmd:python -m unittest discover -s tests | cmd:unittest @ c2f5a37 exit=0 (test_reframe_anamorphic_keeps_display_aspect, cropdetect 456 px); viewed |
| VF-04 | Silent audio track: `loudness` prints invalid JSON (`-Infinity`), `export` fails exit 6. Non-finite → null; skip normalisation below the -70 LUFS gate and say so | complete | - | cmd:python -m unittest discover -s tests | cmd:unittest @ c2f5a37 exit=0 (test_loudness_silence_is_valid_json, test_export_silent_track_is_left_alone) |
| VF-05 | `export` writes 96 kHz AAC (loudnorm upsamples to 192 kHz). Resample to 48 kHz | complete | - | cmd:python -m unittest discover -s tests | cmd:unittest @ c2f5a37 exit=0 (_sample_rate == 48000 in two-pass and silent exports) |
| VF-06 | `fetch` option injection: a URL starting with `-` is parsed by yt-dlp as an option (`--version` ran; `--exec` would run commands). `--` separator + http(s) scheme check | complete | - | cmd:python -m unittest discover -s tests | cmd:unittest @ c2f5a37 exit=0 (test_fetch_rejects_option_like_urls, test_fetch_argv_is_safe) |
| VF-07 | Contract: usage errors print argparse text with no JSON; unexpected exceptions print a traceback. JSON error for both (exit 2 / exit 6) | complete | - | cmd:python -m unittest discover -s tests | cmd:unittest @ c2f5a37 exit=0 (CliContractTest, test_usage_errors_are_json) |
| VF-08 | doctor passes with ffprobe missing although every media command needs it. ffprobe becomes part of the FFmpeg check | complete | - | cmd:python -m unittest discover -s tests | cmd:unittest @ c2f5a37 exit=0 (test_missing_ffprobe_fails_doctor_and_commands) |
| VF-09 | captions: `return_timestamps="chunk"` works only because it is truthy; last chunk with no end → zero-length cue; error tail slices 400 *lines*; GPU lock gives up after 5 s while AssetForge queues (ASSETFORGE_AUDIO_GPU_WAIT, 4 h) and POSIX blocks forever; `except ImportError` wraps the `yield` | complete | - | cmd:python -m unittest discover -s tests + real Whisper run >30 s | cmd:unittest @ c2f5a37 exit=0 incl. gated CaptionsRealTest on a 48.7 s spoken clip (segment 14 cues to 48.76 s; --words 41 cues) + test_gpu_lock_contention_times_out |
| VF-10 | `info`: `Fraction("0/0")` crashes; attached cover art is reported as the video stream (mp3 → 300×300 @ 90000 fps). Skip attached pictures, guard fps | complete | - | cmd:python -m unittest discover -s tests | cmd:unittest @ c2f5a37 exit=0 (test_info_ignores_attached_cover_art, test_info_audio_only_and_loudness_work, test_ratio_and_number_guards) |
| VF-11 | Output suffix other than .mp4/.m4v/.mov silently breaks the "MP4 out" contract. Usage error | complete | - | cmd:python -m unittest discover -s tests | cmd:unittest @ c2f5a37 exit=0 (.mkv output -> exit 2) |
| VF-12 | No explicit stream map. `-map 0:V:0 -map 0:a:0?` (no cover art, first audio), `-sn -dn` | complete | - | cmd:python -m unittest discover -s tests | cmd:unittest @ c2f5a37 exit=0 (-map 0:<video idx> / 0:<audio idx>, -sn -dn in _encode) |
| VF-13 | Paths starting with `-` reach FFmpeg as options (output position). Pass absolute paths | complete | - | cmd:python -m unittest discover -s tests | cmd:unittest @ c2f5a37 exit=0 (all argv paths absolute via _arg) |
| VF-14 | Single-pass (dynamic) loudnorm pumps. Two-pass linear from the before-measurement `export` already makes; report the normalisation type used | complete | VF-04 | cmd:python -m unittest discover -s tests | cmd:unittest @ c2f5a37 exit=0 (test_export_shorts_two_pass_loudness: after within 1 LU); repro -21.75 -> -14.05 LUFS linear |
| VF-15 | `videoforge.cmd` without `.venv` cannot import the package; Install.ps1 has no Python ≥3.11 check, writes `.pth` ASCII (non-ASCII roots break), `-Rollback` deletes instead of swapping | complete | - | cmd:powershell -File Install.ps1 | cmd:powershell -File Install.ps1 @ c2f5a37 exit=0; -Rollback x3 exit=0 (.venv.prev kept); launcher fallback without .venv prints version (old launcher: No module named videoforge) |
| VF-16 | Tests: missing-provider paths skip wherever the provider is installed; `PureMathTest` gated on FFmpeg; no rotation/SAR/silence/same-file/usage-JSON coverage | complete | VF-01..14 | cmd:python -m unittest discover -s tests | cmd:python -m unittest discover -s tests @ c2f5a37 exit=0 (55 tests, 2 env-gated skips; gated pair run separately OK) |
| VF-17 | `reference/` release exclusion exists only in prose. `export-ignore` in .gitattributes | complete | - | cmd:git archive --format=zip HEAD | cmd:git archive --worktree-attributes --format=tar HEAD @ c2f5a37 exit=0 (0 reference/ entries) |
| VF-18 | doctor probes providers serially (yt-dlp onefile cold `--version` 2.7 s); `export` runs ffprobe 4× (2 redundant). Parallel probes, reuse probe results; before/after numbers | complete | - | cmd:videoforge doctor --json | cmd:in-process interleaved x5: doctor probes serial 1.205 s -> parallel 1.096 s; fetch pre-run 1.128 s -> 0.018 s; media hot path 0.041 -> 0.017 s; export ffprobe runs 4 -> 2 |
| VF-19 | Untidy: dead reason branch in `hyperframes_provider`, duplicate version helpers, unused `providers.get()`, provider hints chosen by string-matching messages | complete | - | cmd:python -m unittest discover -s tests | cmd:uvx ruff@0.17.6 check src tests scripts @ c2f5a37 exit=0 |
| VF-20 | Features: `--start/--end` trim; `--focus` crop position; `--fit blur` (blurred fill); presets `tiktok`, `instagram-feed` (4:5) + aspect 4:5; `export --lufs/--crf` | complete | VF-02 | cmd:python -m unittest discover -s tests | cmd:unittest @ c2f5a37 exit=0 (blur/trim/focus, 4:5, tiktok + --lufs/--crf); viewed contact sheet |
| VF-21 | Features: readable caption cues (word timestamps, `--max-chars`, 2-line wrap, max cue length); `burn` command + `export --captions` (libass, Windows-path safe) | complete | VF-09 | cmd:python -m unittest discover -s tests + real burn on this repo's path | cmd:unittest @ c2f5a37 exit=0 (shape_cues x4, burn on a spaced/comma path, caption sync under --start fails without fix); viewed burned frames |
| VF-22 | Features: `thumbnail` (representative or timed frame); `fetch --no-playlist` default, `--ffmpeg-location`, probes downloaded files, `--max-height`; richer `info` (display size, rotation, SAR, avg fps, bitrate, audio codec/rate/channels) | complete | VF-06 | cmd:python -m unittest discover -s tests | cmd:unittest @ c2f5a37 exit=0 (thumbnail sized+timed, info fields, fetch argv); real network fetch NOT RUN this release |
| VF-23 | Docs/drift: AGENTS.md (captions/render missing, "future caption work"), WORKSPACE_OWNERSHIP version, PROJECTS.md row, STATE trimmed to current truth, README/CHANGELOG/DECISIONS, version 0.3.0 | complete | VF-01..22 | cmd:python scripts/check_versions.py | cmd:python scripts/check_versions.py @ c2f5a37 exit=0 (0.3.0); AGENTS.md rewritten (no host block) |
| VF-24 | Release 0.3.0 through the project path: gate, push, CI on exact SHA, alerts, tag, zip+SHA256SUMS, download-back verify, reinstall, doctor | complete | VF-23 | cmd:gh release view v0.3.0 | cmd:gh run watch 48155861400 @ 448ae15 exit=0 (8/8; first run on e302014 failed Ubuntu caption-sync bar, fixed); alerts dependabot 0 / secret 0 / code-scanning unavailable; cmd:gh release download v0.3.0 + sha256sum -c @ v0.3.0 exit=0 (byte-identical); cmd:Install.ps1 exit=0; cmd:videoforge doctor --json exit=0 PASS 0.3.0 |
| VF-25 | 0.3.1: post-release re-verify (verifier PASS on the 3 fixes, gated Whisper+HyperFrames on 0410c4d) found `--start` on sparse-keyframe MPEG-TS writing audio-only output with exit 0; encodes now check for a video stream and retry with exact seek; thumbnail too | complete | VF-24 | cmd:python -m unittest discover -s tests | cmd:unittest test_start_on_sparse_keyframe_ts_keeps_video @ 78a2ce8 exit=0 (fails on 0410c4d: video False); gated CaptionsRealTest+HyperframesRealTest @ 0410c4d exit=0 (73.2 s); cmd:gh run watch 48158315681 @ 78a2ce8 exit=0 (8/8); alerts 0/0; cmd:gh release download v0.3.1 + sha256sum -c exit=0 byte-identical; cmd:Install.ps1 exit=0; cmd:videoforge doctor --json exit=0 PASS 0.3.1 |

## Decisions (audit evidence, 2026-12-08, baseline `8595820`)

Baseline measured this session: `python -m unittest discover -s tests` → 22 OK,
3 skipped (STATE said 2: yt-dlp now on PATH skips the exit-4 test), 10.5 s;
`check_versions.py` exit 0; `videoforge doctor --json` PASS exit 0, 2.0 s warm;
single provider probes: ffmpeg 0.20 s, yt-dlp 2.72 s (cold), node 0.09 s,
hyperframes 0.11 s. Repo inbox: 0 issues, 0 PRs, Dependabot 0, secret scanning 0,
code scanning unavailable. Workspace 34 MB (`.venv` 14 MB + `.venv.prev` 14 MB, git 2.6 MB).

Reproductions (scratch clips from lavfi, `PYTHONPATH=src`):
- VF-01: `reframe same2.mp4 <absolute path of same2.mp4>` exit 0, source 217,612 → 73,623 bytes (destroyed). Relative `./same.mp4` was caught by FFmpeg's name check only.
- VF-02: clip with `display_rotation 90`: `info` reports 640×360; reframe 9:16 crops a 202×360 strip of the 360×640 frame. Frame SSIM vs correct reference 0.414 (viewed: zoomed strip).
- VF-03: 640×360 SAR 4:3 padded to 1:1 → picture aspect 1.78 instead of 2.37 (viewed).
- VF-04: anullsrc track: `loudness` emits `"input_i": -Infinity`; `export` → `aac: Input contains (near) NaN/+-Inf`, exit 6.
- VF-05: `export` output `aac,96000`.
- VF-06: `videoforge fetch -- --version out` exit 0, files `["2026.12.06"]` (yt-dlp ran its own `--version`). `yt-dlp ... -- --version` → "not a valid URL".
- VF-07: `videoforge reframe` (missing args) → exit 2, empty stdout.
- VF-09: transformers 4.57.3 `_forward`: `generate_kwargs["return_timestamps"] = bool(return_timestamps)` — "chunk" is undocumented, truthy. AssetForge `audio.gpu_lock` waits `ASSETFORGE_AUDIO_GPU_WAIT` (default 4 h) on the same 1-byte msvcrt/flock lock.
- VF-10: mp3 with attached cover → `"width": 300, "fps": 90000.0, "codec": "mjpeg"`.
- Backroom second opinion (local Qwen3-14B, raw source, no findings given): 10 claims; 2 valid and already listed (non-MP4 suffix vs `+faststart` → VF-11; silent overwrite → VF-01); 8 checked against the code and rejected (e.g. "switch loudness pass to `-v error`" would remove the loudnorm JSON it parses; "`-af` not passed" — it is).

Verifier (independent Sonnet pass on 3003f9a): FAIL with 3 defects — Install.ps1 -Rollback rename race (access denied on `.venv.swap`), burned captions drift under `--start`, silent-track export kept 44.1 kHz. All fixed in c2f5a37 with regression coverage.

Release intent: 0.3.0 (new commands/flags; existing JSON keys, flags and exit codes kept, additions only), published through the project's release path.

## Assumptions

- This machine's FFmpeg 9.1 is the reference; CI's FFmpeg (apt/choco) may differ in loudness decimals, so tests assert tolerances.
- Platform shapes: Shorts/Reels/TikTok 1080×1920, YouTube 1920×1080, Instagram feed 1080×1350 (4:5); -14 LUFS integrated, -1.5 dBTP.
