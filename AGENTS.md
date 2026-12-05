# Video-Forge agent runbook

Video-Forge finishes a clip for viewers: reframe, loudness, platform exports, and
source-footage ingest. AssetForge (`assetforge video`, `docs/VIDEO.md` there) owns
asset-video — seamless loops, exact-length retimes, the timecode strip, frames for
atlases. Route by output: a texture/engine/wallpaper asset goes to AssetForge; a
short/reel/platform file goes here.

## Cold start

```text
videoforge doctor --json      provider checks; exit 5 means FFmpeg is missing
videoforge providers --json   version, path and `use` line per provider
videoforge info SRC --json    size/fps/duration/codec/audio before choosing a finish
```

## Contract (mirrors AssetForge)

- Every command prints one JSON document on stdout. A failure prints one
  `{"error": {"message", "code", "kind"}}` object on stdout and the plain line on stderr.
- Exit codes: `0` ok, `2` usage, `3` input missing, `4` provider unavailable,
  `5` doctor FAIL, `6` run failure.
- Output is H.264 yuv420p MP4 with `+faststart`, even dimensions throughout.
- `export` reports loudness before and after; do not claim -14 LUFS without that pair.
- `fetch` is the only network command, and only through yt-dlp, only into the folder named.

## Providers

`videoforge providers --json` is the truth. `FFMPEG_EXE` / `YTDLP_EXE` / `NODE_EXE` are
decisions: a set-but-wrong path makes that provider unavailable, never bypassed for
another install. Nothing here installs or downloads a provider — `fetch` downloads
*footage*, with yt-dlp, when the user asks for a URL. The Whisper speech runtime belongs
to AssetForge (`assetforge audio-setup speech`); Video-Forge only detects it read-only
for future caption work.

## Boundaries

- No shell strings, no arbitrary scripts: FFmpeg/yt-dlp are called with argument lists.
- No asset-video here (loops/retime/timecode/frames → AssetForge), no generation
  (→ comfy-forge / AssetForge audio), no uploading anywhere.
- Candidates and their evidence: `docs/UPSTREAM-EVALUATIONS.md`.

## Changing the code

Gate:

```text
python -m unittest discover -s tests
```

Tests generate their clip with FFmpeg's lavfi sources and skip when FFmpeg is absent;
say which ran. Version: `VERSION`, `pyproject.toml`, `src/videoforge/__init__.py` and the
top CHANGELOG entry must agree. Progress: `STATE.md`. Policy: `DECISIONS.md`.
Ownership: `WORKSPACE_OWNERSHIP.md`.
