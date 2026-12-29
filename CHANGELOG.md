# Changelog

## 0.5.1 — 2026-12-29

### Fixed

- `fetch` finds the file it downloaded when the title holds `?`, `:`, `|`, quotes, accents or emoji. It used
  to answer with a path that does not exist and no error.
- `fetch` hands yt-dlp the installed Node.js (22 or newer), which YouTube needs: without it formats were
  missing and nothing said so. yt-dlp's own warnings are now in `warnings`.
- Colours stay the same for RGB clips, GIFs, screen recordings, full-range video and untagged SD footage.
  They came out in the wrong colour matrix and without a tag, so players and YouTube showed shifted reds and
  greens. Every export is now BT.709 and says so.
- An export or render that takes longer than an hour is no longer cut off without a result.

## 0.5.0 — 2026-12-23

Titles, lower thirds and motion graphics from HTML, start to finish, for any agent.

### Added

- `compose DIR`: a starter HTML page at any size, with a title, a subtitle and motion. It needs no provider
  and no network, and with its default text it passes `check --strict`.
- `check PROJECT`: HyperFrames' lint, runtime, layout, contrast and craft checks as one short answer, errors
  first, each with its element, second and fix. Exit 5 on FAIL. `--strict` fails on any warning; `--at`
  picks the seconds.
- `snapshot PROJECT OUTDIR`: stills and one labelled sheet without rendering. It replaces stills of the
  same name in the folder and touches nothing else.
- `render` writes `.mov` (ProRes 4444) and `.webm` (VP9) with transparency, and takes `--fps`,
  `--variables` (template text from JSON), `--start` and `--end`.
- `docs/COMPOSITIONS.md`: how to write a page, for any agent.

### Changed

- `render` fails when an image, video or font did not load. It used to report success with a hole in the
  picture. `--allow-missing` brings that back.
- `render` answers exit 3 for a folder without `index.html` (was 6), writes its output only on success, and refuses to
  replace a file the page uses.
- Exit code 5 now means "doctor or check FAIL".

### Fixed

- An output path that runs through a file, or names a folder, is a usage error (exit 2) in every command. It
  was reported as an internal error.
- HyperFrames now uses the FFmpeg that `FFMPEG_EXE` names, checks for no updates, never updates itself and
  leaves no process running.
- `render` no longer stands still on a busy computer. HyperFrames encodes with a low-priority FFmpeg that got no
  turn while other programs filled the CPU; it now encodes after the capture at normal priority.

## 0.4.0 — 2026-12-22

Video an AI cannot watch can now be measured, and HDR and 4K sources keep their quality.

### Added

- `inspect SRC [--sheet OUT.png] [--tiles N] [--start --end]`: one pass over every frame and the
  sound. It lists frozen spans, black flashes, repeated frames (stutter, or footage raised from a
  lower frame rate, with the real `unique_fps`), cuts, timestamp gaps, motion per second,
  brightness, silence, true peak over full scale, and sound and picture that end apart, each with
  its second. `--sheet` writes evenly spaced frames as one picture and the answer lists the second
  every tile shows. FFmpeg only, no vision model needed.
- `export --size WxH`, as `reframe` has.
- `info` reports `hdr` (`hlg`, `pq` or null) and the length of the picture and of the sound.
- `HYPERFRAMES_EXE` may name the package's `hyperframes.mjs` directly.

### Changed

- `export --preset youtube` keeps a source that fills 1440p, 4K or 8K at that size. It used to
  shrink everything to 1080p; `--size 1920x1080` still does.
- AAC audio is 384 kbit/s for stereo (192 mono, 512 surround), YouTube's upload advice. It was 160.
- `plan "add subtitles to my video"` starts with `captions`, which makes the file `burn` needs.

### Fixed

- HDR footage (HLG from phones, PQ) was written into 8-bit H.264 unconverted and played grey and
  flat. `reframe`, `export`, `burn` and `thumbnail` now convert it to BT.709; mid-tones keep their
  level and highlights roll off.
- Captions: a sentence that barely overflowed left a one-word cue. The two cues now share the words.

## 0.3.6 — 2026-12-18

Dependency pins brought up to date, each proven. Commands, flags, JSON keys and exit
codes are unchanged.

### Changed

- HyperFrames re-proven on 0.10.49 (was 0.10.46): `render --quality draft` of a
  hand-written composition and the gated `HyperframesRealTest` pass. Release notes
  0.10.47–0.10.49 list no change to `render --output --quality`, the `bin/hyperframes.mjs`
  entry or the Node >= 22.19 floor. HyperFrames stays an optional provider that this
  forge never installs.
- The prompt gallery (main only, not in release zips) is re-vendored at upstream
  `dcceee1701`: the one upstream change is a new README section; the 707-file tree
  matches upstream byte for byte.

## 0.3.5 — 2026-12-18

Agent guidance only. Commands, flags, JSON keys and exit codes are unchanged.

### Changed

- `AGENTS.md` gains the learning-loop rule: read `lesson-inbox/` before working and take
  each lesson on its merits, and hand anything learned about another owner's tool, forge
  or skill that the next agent should not have to rediscover to that owner through the
  bundle's lesson tool.
- `tests/test_repo.py` lists the inbox and the bundle's lesson tool as names the docs use
  for things that are not files of this release.

## 0.3.4 — 2026-12-17

Dependency pins brought up to date, each proven by a real run. Commands, flags, JSON
keys and exit codes are unchanged.

### Changed

- CI lints with ruff 0.17.8 (was 0.17.6); `AGENTS.md`, `docs/RELEASE.md` and `STATE.md`
  name the same pin.
- HyperFrames re-proven on 0.10.46 (was 0.10.25): `render --quality draft` of a
  hand-written composition and the gated `HyperframesRealTest` pass. HyperFrames stays
  an optional provider that this forge never installs.
- yt-dlp re-proven on 2026.12.12 (was 2026.11.23): a real `fetch` of a small CC0 clip
  downloads and probes. yt-dlp stays optional.
- `upstreams.json` declares the external dependencies and their tested versions; the
  prompt gallery pin is corrected to the upstream commit the vendored copy matches
  byte for byte (`92aee2f586`; the earlier `cb7d3c3` does not resolve upstream).

## 0.3.3 — 2026-12-15

Agent-contract fixes and release hygiene. Existing commands, flags, JSON keys and exit
codes are kept; everything below is a fix or an addition.

### Fixed

- `plan` ranked itself (and `capabilities`) as the best match for ordinary requests; the
  meta commands are no longer candidates. Common wording now routes: "subtitles",
  "transcribe", "srt" to `burn`/`captions`; "vertical", "short", "reel", "tiktok",
  "normalize" to `export`; "download", "youtube" to `fetch`; "cover", "poster", "still"
  to `thumbnail`; "html", "animation" to `render`. Each match's `next` is a concrete
  command line instead of a `--help` pointer.
- Thirteen arguments had empty help in `capabilities` (every `src`, `reframe --aspect`
  and `--fit`, `export --preset`, `burn --crf`, `render --quality`, `fetch` outdir).
- AGENTS.md promised a `capabilities` full-dump flag that did not exist and an empty
  stderr that the CLI did not deliver; both are now true (below) and tested.
- `Install.ps1` builds the venv from the base interpreter (`sys._base_executable`), so a
  `python` on PATH that is another tool's venv is never inherited; the launcher and the
  installer run Python with `-P`, so the caller's folder cannot shadow the package.
- The 0.3.2 release zip was not built by this project's release path (it carried
  `reference/`, a lowercase asset name and a lightweight tag). 0.3.3 is the first
  release cut through `docs/RELEASE.md`; the 0.3.2 asset stays as published.

### Added

- `capabilities --full`: every command with every argument.
- Error envelopes carry `fix` and `next` (the exact command to run next:
  `videoforge capabilities <cmd> --json` after a usage error, `videoforge doctor --json`
  after a provider or run failure). With `--json` a failure keeps stderr empty; without
  it the one plain stderr line stays.
- `doctor` checks that are not PASS carry a `fix` (the provider's install hint; Node now
  has one).
- `CLAUDE.md` (`@AGENTS.md`), `docs/RELEASE.md` (the one release path, ending with the
  install and doctor), a CodeQL workflow, and a Windows CI step that runs `Install.ps1`
  under Windows PowerShell 5.1.
- Tests: contract envelope (exit 2, empty stderr, runnable `next`), listing byte ceiling,
  plan routing table, release-archive contents, public-text guard.

### Changed

- JSON goes out compact when stdout is not a terminal (indented on a terminal).
- `forge_mcp.py` is linted in CI and the gate; its `full=true` capabilities call uses
  `capabilities --full`.

## 0.3.2 — 2026-12-11

### Added

- `capabilities` (one line per command) and `capabilities NAME` (one command's
  arguments), generated from the argument parser.
- `plan "<request>"`: keyword routing of a plain-language request to commands.
- `--json` accepted on every command (output was already JSON).
- `forge_mcp.py`: an opt-in stdio MCP bridge with the tools plan, capabilities, doctor
  and run; never started automatically.
- `tests/test_agent_contract.py`: the agent-contract checks, run in the suite and CI.

## 0.3.1 — 2026-12-08

### Fixed

- `reframe`/`export` with `--start` on a stream without a usable seek index (MPEG-TS with
  sparse keyframes and a non-zero start time) wrote an audio-only file and reported
  success: FFmpeg's input seek landed past the only keyframe, decoded no video and still
  exited 0. Every encode now checks that a video stream was written; if an input seek
  lost it, the encode is redone with an exact seek after decoding (burned captions
  stay on source time), and a clip that still yields no video fails with exit 6.
- `thumbnail --at` on the same kind of source failed with "produced no output"; it now
  retries with an exact seek.

## 0.3.0 — 2026-12-08

Full audit and upgrade. Existing commands, flags, JSON keys and exit codes are kept;
everything below is a fix or an addition.

### Fixed

- **Source destroyed when the output path resolved to the input** (e.g. an absolute
  path to the same file): refused with exit 2 before FFmpeg runs. Every output is now
  written to a temporary sibling and moved into place only on success, so a failed
  encode no longer leaves a partial file or clobbers a previous good one.
- **Rotated phone footage was cropped from its stored size**, not the displayed one
  (a 9:16 crop of a rotated clip zoomed into a narrow strip). Crop/pad geometry is now
  computed inside the filtergraph from the decoded, autorotated frame.
- **Anamorphic (non-square-pixel) sources were distorted** by reframe/export; pixels
  are resampled to square first.
- **Silent audio tracks**: `loudness` printed invalid JSON (`-Infinity`) and `export`
  failed with exit 6. Silence now reports null values and `silent: true`, and export
  leaves it unchanged with a warning. JSON output refuses NaN/Infinity outright.
- **`export` wrote 96 kHz AAC** (loudnorm upsamples internally); export audio is
  48 kHz, silent tracks included.
- **`fetch` option injection**: a URL starting with `-` reached yt-dlp as an option.
  Only http(s) URLs are accepted, passed after `--`.
- **Usage errors and unexpected exceptions printed text/tracebacks** instead of the
  JSON error document; both are JSON now (exit 2 / exit 6, `internal_error`).
- **doctor passed with ffprobe missing**, though every media command needs it;
  ffprobe is part of the FFmpeg check (`FFPROBE_EXE` joins the decision variables).
- **`info`** crashed on `0/0` frame rates and reported attached cover art as the
  video stream; cover art is skipped, and audio-only files report `video: false`
  (so `loudness` works on audio files).
- **captions**: the worker passed an undocumented `return_timestamps="chunk"` that
  only worked because it is truthy; an open-ended last segment became a zero-length
  cue; the failure message sliced 400 *lines* of stderr; the GPU lock gave up after
  5 s on Windows (blocked forever on POSIX) instead of queueing like AssetForge
  (`ASSETFORGE_AUDIO_GPU_WAIT`, default 4 h).
- Outputs with a non-MP4/MOV suffix silently broke the H.264-MP4 contract (now exit
  2); explicit stream mapping (first real video + first audio, no subtitle/data
  streams); paths that start with `-` can no longer read as FFmpeg options.
- `videoforge.cmd` without a `.venv` could not import the package; `Install.ps1`
  checks for Python 3.11+ (falls back to the `py` launcher, `VIDEOFORGE_PYTHON`
  overrides), writes the `.pth` as UTF-8, and `-Rollback` now swaps instead of
  deleting the current environment.

### New

- `reframe`/`export`: `--start`/`--end` trim, `--focus X[,Y]` crop position,
  `--fit blur` (blurred fill instead of bars), `--crf`, `--captions FILE` burn-in
  in the same encode (cue times stay the source's when trimming with `--start`);
  aspect `4:5`.
- `export`: two-pass **linear** loudness normalisation from the measurement it
  already takes (reports `normalization`, `loudness_after_true_peak`,
  `lra_target`, `warnings`); presets `tiktok` and `instagram-feed` (1080×1350);
  `--lufs` override.
- `burn SRC CAPTIONS OUT`: libass burn-in of SRT/VTT/ASS with `shorts`, `classic`
  and `boxed` looks (`--font-size`); Windows paths with spaces and drive colons are
  safe.
- `thumbnail SRC OUT.png|.jpg`: most representative frame or `--at T`, `--size`
  crop-fill.
- `captions`: readable cue shaping (`--max-chars 42`, `--lines 2`,
  `--max-duration 7`; split at sentence ends, commas and pauses, no overlaps,
  minimum display time) and `--words` word-level timings for shorts-style captions;
  `--max-chars 0` keeps Whisper's raw segments.
- `fetch`: one video per playlist URL unless `--playlist`; `--max-height`; the
  resolved FFmpeg is handed to yt-dlp for merging; downloaded files are probed
  (`media`).
- `info`: `display_width`/`display_height`, `rotation`, `sar`, `avg_fps`,
  `bit_rate`, `format`, stream indexes, audio codec/sample rate/channels.
- `loudness`: `--start`/`--end`, `silent`.

### Changed

- doctor/providers probe in parallel; media commands resolve FFmpeg by path
  without a version probe, and `fetch` no longer runs `yt-dlp --version` first
  (~1.1 s saved per fetch here); `export` probes 2 files instead of 4.
- CI lints with ruff (pinned 0.17.6); release zips exclude `reference/` through
  `.gitattributes` `export-ignore` instead of a remembered pathspec.
- AGENTS.md describes every command and the current contract.

## 0.2.1 — 2026-12-06

Presentation-only patch on 0.2.0: no runtime code changed.

### Changed

- Public presentation: the README demo is now also embedded as an animated
  GIF (`docs/presentation/demo.gif`), because GitHub does not play
  repo-committed MP4 files inline; the MP4 remains in the repo for download.
- Reference material: the MIT awesome-opus5-5-videos prompt gallery is
  vendored under `reference/opus5-5-videos/` (licence retained) as
  inspiration for HTML `render` compositions. It is not runtime code and
  not a dependency, and it is excluded from the release zip (main only).

## 0.2.0 — 2026-12-05

### New

- `videoforge captions SRC OUT.srt [--format srt|vtt] [--language en]`: timed
  captions from Whisper speech-to-text, reusing AssetForge's installed speech
  runtime read-only (whisper-large-v3-turbo; detected through the
  `whisper-runtime` provider, exit 4 with the `assetforge audio-setup speech`
  hint when absent — Video-Forge never builds a second runtime). FFmpeg
  extracts the soundtrack at 16 kHz mono; chunk timestamps become the caption
  cues.
- `videoforge render PROJECT OUT.mp4 [--quality draft|standard|high]`: renders
  an HTML composition project (HyperFrames) to MP4. HyperFrames is an optional
  detected provider (HYPERFRAMES_EXE is a decision, probed alone): the forge
  installs none of it, and the first render's headless-Chrome download is the
  provider's own. Usage telemetry is opted out for the child process unless
  the user already set HYPERFRAMES_NO_TELEMETRY.
- `fetch` (from 0.1.0) is now proven end-to-end against a real URL on a
  machine with yt-dlp installed; it stays optional in code (exit 4 when
  absent).

### Changed

- Provider detection: `HYPERFRAMES_EXE` joins `FFMPEG_EXE`/`YTDLP_EXE`/
  `NODE_EXE` as a set-var-is-a-decision variable. HyperFrames itself is run
  through its Node entry point, never through a shell.
- CI on GitHub Actions (Windows + Ubuntu, Python 3.11–3.14) with a
  version-agreement check covering VERSION, pyproject.toml, the package
  version and this changelog.
- Public presentation: the README's demo video is itself a `render` output
  (an HTML title composition finished to MP4), with extracted frames as the
  gallery stills.

Standard library only; Python 3.11+. Output remains H.264 yuv420p MP4 with
`+faststart` and even dimensions for the FFmpeg commands.

## 0.1.0 — 2026-12-05

First release. Created as the editorial-video sibling of AssetForge after the 2026-12-05
candidate sweep recorded in AssetForge's `docs/UPSTREAM-EVALUATIONS.md`: the editorial
tools on that list (captions/reframe/loudness platform finishing, HTML-to-MP4, shorts
pipelines, source ingest) are a different product from AssetForge's asset-video, so they
get their own forge instead of bloating it.

### New

- `videoforge doctor` / `providers`: read-only detection of FFmpeg (required), yt-dlp,
  Node, AssetForge's Whisper speech runtime (read-only reuse), and HyperFrames (candidate,
  detected only). A set `FFMPEG_EXE`/`YTDLP_EXE`/`NODE_EXE` is a decision: probed alone,
  reported when wrong.
- `videoforge info`: size, fps, duration, codec, pixel format, audio presence via ffprobe.
- `videoforge loudness`: integrated LUFS, loudness range and true peak via FFmpeg's
  `loudnorm` analysis pass, with the predicted output for a target (default -14 LUFS).
- `videoforge reframe`: crop or pad to 9:16 / 16:9 / 1:1 at the canonical size
  (1080x1920 / 1920x1080 / 1080x1080), or an explicit even `WxH`.
- `videoforge export`: platform presets `shorts` / `reels` / `youtube` — canonical shape
  centre-crop plus single-pass loudness normalisation to -14 LUFS, measured before and
  after in the JSON report.
- `videoforge fetch`: yt-dlp ingest of source footage into a named folder; exit 4 with an
  install hint when yt-dlp is absent (the state on the authoring machine at 0.1.0).

Output is H.264 yuv420p MP4 with `+faststart`, even dimensions throughout. Standard
library only; Python 3.11+. Local Git only — no remote, not published.
