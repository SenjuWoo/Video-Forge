# Video-Forge agent runbook

Video-Forge finishes a clip for viewers: reframe, loudness, platform exports, captions
(timed SRT/VTT and burn-in), thumbnails, HTML-to-MP4 renders and source-footage ingest.
AssetForge (`assetforge video`, `docs/VIDEO.md` there) owns asset-video (loops, retimes,
the timecode strip, frames for atlases). Route by output: a texture/engine/wallpaper asset
goes to AssetForge; a short/reel/platform file goes here.

## Cold start

```text
videoforge plan "<task>" --json        ranked commands for a plain request, each with a next line
videoforge capabilities --json         one line per command (--full: every argument)
videoforge capabilities NAME --json    one command's arguments, choices and defaults
videoforge doctor --json               provider checks; exit 5 means FFmpeg or ffprobe is missing
videoforge info SRC --json             displayed size, rotation, SAR, fps, duration, codecs, audio
```

Launcher on Windows: `videoforge.cmd` in this folder (the installed `videoforge` on PATH).

## Commands

```text
info SRC | loudness SRC [--target -14] [--start --end]
inspect SRC [--sheet OUT.png --tiles 12] [--start --end]        what happens over time, measured
reframe SRC OUT --aspect 9:16|16:9|1:1|4:5 [--fit crop|pad|blur] [--size WxH] [--focus X[,Y]]
        [--start T --end T] [--crf 18] [--captions FILE --style shorts|classic|boxed]
export SRC OUT --preset shorts|reels|tiktok|youtube|instagram-feed [--size] [--lufs] [--fit] [--focus]
        [--start --end] [--crf] [--captions FILE --style]       two-pass loudness, before/after
burn SRC CAPTIONS OUT [--style] [--font-size]                   captions into the picture
thumbnail SRC OUT.png|.jpg [--at T] [--size WxH]
captions SRC OUT.srt|.vtt [--words] [--max-chars 42] [--lines 2] [--language en]
render PROJECT OUT.mp4 [--quality draft|standard|high]         HyperFrames
fetch -- URL OUTDIR [--playlist] [--max-height N]               yt-dlp, http(s) only
```

## See motion you cannot watch

A still shows no freeze, stutter, black flash, cut or missing sound. `inspect` measures every frame and
lists them with their second; `--sheet` puts the span's frames in one picture and says which second each
tile shows. Zoom with `--start`/`--end`; run it on every clip you made or judge, and trust a number over
an impression.

## Contract

- Every command prints one JSON document on stdout, usage errors and crashes included;
  compact off a terminal. No prompts; `--help`/`--version` print text and start nothing.
- A failure prints `{"error": {"message", "code", "kind", "hint"?}, "fix", "next"}`;
  `next` is the exact command to run next (`capabilities <cmd>` for usage, `doctor` for
  provider/run failures). Without `--json` one plain line also goes to stderr (as in
  AssetForge); with `--json` stderr stays empty.
- Exit codes: `0` ok, `2` usage, `3` input missing, `4` provider unavailable,
  `5` doctor FAIL, `6` run failure.
- Video output is H.264 yuv420p MP4/MOV, `+faststart`, even dimensions, written to a temp
  sibling and moved into place on success; an output that is the input is refused.
- Geometry comes from the decoded frame (autorotation and SAR applied), not stored sizes.
- HDR sources (HLG phones, PQ) become BT.709 SDR; the answer names `source_hdr`.
- `export` reports loudness before and after plus the normalisation used; do not claim
  -14 LUFS without that pair.
- Only `fetch` (yt-dlp, URL after `--`, into the named folder) and `render` (HyperFrames
  may fetch fonts/CDN scripts its composition names) touch the network.
- MCP: `python forge_mcp.py` is an opt-in stdio bridge (tools plan / capabilities /
  doctor / run), never auto-started. `tests/test_agent_contract.py` holds this contract.

## Providers

`videoforge providers --json` is the truth. `FFMPEG_EXE` / `FFPROBE_EXE` / `YTDLP_EXE` /
`NODE_EXE` / `HYPERFRAMES_EXE` are decisions: a set-but-wrong path makes that provider
unavailable, never bypassed for another install. Nothing here installs a provider. The
Whisper speech runtime belongs to AssetForge (`assetforge audio-setup speech`); `captions`
runs Video-Forge's worker inside it read-only and takes the shared `gpu.lock` (queue up
to `ASSETFORGE_AUDIO_GPU_WAIT`, default 4 h).

Never run `hyperframes init` for this forge: it installs skills into every agent skill
folder it finds. Write the composition's `index.html` by hand; recipes are in
`reference/opus5-5-videos/` on GitHub main (not in release zips).

## Boundaries

- Argument lists only: no shell strings, no arbitrary scripts.
- No asset-video (AssetForge), no generation, no uploading anywhere.
- Candidate tools and their evidence: `docs/UPSTREAM-EVALUATIONS.md`.

## Changing the code

Read `lesson-inbox/` before working and take each lesson on its merits: reproduce a
defect with a test and fix it, apply anything else that holds, then close it with
`lesson.py done <file> --into <where>` (or `--into "rejected: <reason>"`). Anything
learned about another owner's tool, forge or skill that the next agent should not have
to rediscover goes to that owner through the bundle's `lesson.py drop <owner>`; a defect
is one case, not the scope.

```text
python -m unittest discover -s tests
python scripts/check_versions.py
uvx ruff@0.17.8 check src tests scripts forge_mcp.py
```

Tests make clips with FFmpeg's lavfi sources and skip without FFmpeg; the real Whisper /
HyperFrames tests run only when `VIDEO_FORGE_SPEECH_WAV` / `VIDEO_FORGE_HYPER_PROJECT`
name inputs: say which ran. Version files: `VERSION`, `pyproject.toml`,
`src/videoforge/__init__.py`, top of `CHANGELOG.md`. Release (ends with the install
and doctor): `docs/RELEASE.md`. Current truth: `STATE.md`; open work: `PLAN.md`;
policy: `DECISIONS.md`; ownership: `WORKSPACE_OWNERSHIP.md`; scores: `QUALITY.md`.
