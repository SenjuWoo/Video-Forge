# Video-Forge agent runbook

Video-Forge finishes a clip for viewers: reframe, loudness, platform exports, captions
(timed SRT/VTT and burn-in), thumbnails, HTML-to-MP4 renders and source-footage ingest.
AssetForge (`assetforge video`, `docs/VIDEO.md` there) owns asset-video — seamless loops,
exact-length retimes, the timecode strip, frames for atlases. Route by output: a
texture/engine/wallpaper asset goes to AssetForge; a short/reel/platform file goes here.

## Cold start

```text
videoforge doctor --json      provider checks; exit 5 means FFmpeg or ffprobe is missing
videoforge providers --json   version, path and `use` line per provider
videoforge info SRC --json    stored + displayed size, rotation, SAR, fps, duration, codecs, audio
```

## Commands

```text
info SRC                                   probe (audio-only files report video:false)
loudness SRC [--target -14] [--start --end]
reframe SRC OUT --aspect 9:16|16:9|1:1|4:5 [--fit crop|pad|blur] [--size WxH] [--focus X[,Y]]
        [--start T --end T] [--crf 18] [--captions FILE --style shorts|classic|boxed]
export SRC OUT --preset shorts|reels|tiktok|youtube|instagram-feed [--lufs] [--fit] [--focus]
        [--start --end] [--crf] [--captions FILE --style]       two-pass loudness, before/after
burn SRC CAPTIONS OUT [--style] [--font-size]                   captions into the picture
thumbnail SRC OUT.png|.jpg [--at T] [--size WxH]
captions SRC OUT.srt|.vtt [--words] [--max-chars 42] [--lines 2] [--language en]
render PROJECT OUT.mp4 [--quality draft|standard|high]         HyperFrames
fetch URL OUTDIR [--playlist] [--max-height N]                  yt-dlp, http(s) only
```

## Contract (mirrors AssetForge)

- Every command prints one JSON document on stdout — usage errors and unexpected
  failures included. A failure prints `{"error": {"message", "code", "kind", "hint"?}}`
  on stdout and the plain line on stderr. `--help`/`--version` print text.
- Exit codes: `0` ok, `2` usage, `3` input missing, `4` provider unavailable,
  `5` doctor FAIL, `6` run failure.
- Video output is H.264 yuv420p MP4/MOV with `+faststart`, even dimensions; written to a
  temp sibling and moved into place on success; an output that is the input is refused.
- Geometry is computed in the filtergraph from the decoded frame (autorotation and SAR
  applied), never from stored dimensions.
- `export` reports loudness before and after plus the normalisation used (`linear`
  two-pass when the true-peak ceiling allows); do not claim -14 LUFS without that pair.
- `fetch` and `render` (HyperFrames may fetch fonts/CDN scripts its composition names)
  are the only commands that touch the network; `fetch` only through yt-dlp, only into
  the folder named, URL after `--`.

## Providers

`videoforge providers --json` is the truth. `FFMPEG_EXE` / `FFPROBE_EXE` / `YTDLP_EXE` /
`NODE_EXE` / `HYPERFRAMES_EXE` are decisions: a set-but-wrong path makes that provider
unavailable, never bypassed for another install. Nothing here installs or downloads a
provider. The Whisper speech runtime belongs to AssetForge (`assetforge audio-setup
speech`); `captions` runs Video-Forge's own worker inside it read-only and takes the
shared `gpu.lock` (queue up to `ASSETFORGE_AUDIO_GPU_WAIT`, default 4 h).

Never run `hyperframes init` from or for this forge: HyperFrames 0.10.25's `init`
silently installs six skills into every provider skill folder it finds. Write the
composition's `index.html` by hand (see `reference/opus5-5-videos/` for recipes).

## Boundaries

- No shell strings, no arbitrary scripts: FFmpeg/yt-dlp/HyperFrames are called with
  argument lists.
- No asset-video here (loops/retime/timecode/frames → AssetForge), no generation
  (→ comfy-forge / AssetForge audio), no uploading anywhere.
- Candidates and their evidence: `docs/UPSTREAM-EVALUATIONS.md`.

## Changing the code

Gate:

```text
python -m unittest discover -s tests
python scripts/check_versions.py
ruff check src tests scripts          (CI pins ruff 0.17.6)
```

Tests generate their clips with FFmpeg's lavfi sources and skip when FFmpeg is absent;
the real Whisper / HyperFrames tests run only when `VIDEO_FORGE_SPEECH_WAV` /
`VIDEO_FORGE_HYPER_PROJECT` name inputs — say which ran. Version: `VERSION`,
`pyproject.toml`, `src/videoforge/__init__.py` and the top CHANGELOG entry must agree.
Progress: `STATE.md`. Plan: `PLAN.md`. Policy: `DECISIONS.md`. Ownership:
`WORKSPACE_OWNERSHIP.md`. Release zips: `git archive` (`reference/` is `export-ignore`).

## Agent contract (all forges)

- Every command accepts `--json` (JSON on stdout; errors are one JSON envelope on stdout, stderr stays empty, exit 2 = usage). `--version` exits 0.
- ``videoforge.cmd <cmd>`` — `capabilities` is brief by default (full dump behind its flag); `doctor` and `plan "<task>"` exist on every forge.
- MCP: opt-in MCP bridge `forge_mcp.py`: tools `plan` / `capabilities` / `doctor` / `run`, stdio, never auto-started.
- Conformance: this repo's `test_agent_contract.py` runs in its suite/CI.
