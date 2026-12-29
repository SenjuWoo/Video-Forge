# State

Latest change, 0.5.1 (2026-12-29): see the top of `CHANGELOG.md`; evidence in `QUALITY.md`. The open rows of the audit of that day are in the bundle's `PLAN.md` (T01).

Current truth only. Release history: `CHANGELOG.md` + git tags. Open work: `PLAN.md`.
Release steps: `docs/RELEASE.md`.

- **Goal:** editorial video finishing for coding agents: probe, reframe, loudness,
  platform exports, captions (timed + burned in), thumbnails, HTML compositions
  (compose, check, snapshot, render), yt-dlp ingest; one JSON document per command, stdlib-only Python 3.11+.
- **Version:** 0.5.1, released. Public repo https://github.com/SenjuWoo/Video-Forge (MIT).
- **Last released:** `v0.5.1` @ `bba11e2` (2026-12-29): `ci` (run 52637536239) and `codeql` (52637536173) green on that SHA,
  no open alerts, asset `Video-Forge-0.5.1.zip` sha256
  `d04f5eb5535b971f0ec3a6fe34a1fb0a9fdb8594fe54d87f290ff570daba3078` equal after download, installed here,
  doctor PASS. The installed runtime is this checkout (`.venv` `.pth` to `src`); no skill copies. Rollback zip: 0.5.0.

## Map

```text
src/videoforge/cli.py          argparse (usage errors -> JSON), dispatch, error envelope (fix/next),
                               ROUTES (plan synonyms + next lines), capabilities [NAME|--full]
src/videoforge/agent.py        capabilities/plan generated from the parser; meta commands never routed
src/videoforge/media.py        probe/info, loudness (two-pass), shape_filter (in-graph geometry),
                               _encode (atomic, mapped), reframe, export, burn, thumbnail, fetch
src/videoforge/composition.py  HTML pages through HyperFrames: compose (starter), check, snapshot, render
src/videoforge/inspection.py   inspect: per-frame metrics -> frozen/black/repeats/cuts/motion, sound, timed sheet
src/videoforge/captions.py     Whisper runtime orchestration, gpu.lock, cue shaping, SRT/VTT
src/videoforge/captions_worker.py   runs INSIDE AssetForge's speech runtime (never imports us)
src/videoforge/providers.py    provider records (parallel doctor), path-only hot-path resolvers
forge_mcp.py                   opt-in stdio MCP bridge (fleet template; only the FORGE block is ours)
tests/test_videoforge.py       lavfi fixtures (rotated, anamorphic, silent, audio-only, sparse-keyframe TS)
tests/test_composition.py      stand-in HyperFrames (Python through NODE_EXE) + the gated real run
tests/test_agent_contract.py   envelope, byte ceiling, plan routing, capabilities, MCP handshake
tests/test_repo.py             release-archive contents, AGENTS/CLAUDE shape, public-text guard
scripts/check_versions.py      VERSION / pyproject / __init__ / CHANGELOG agreement
Install.ps1, videoforge.cmd    repo-local .venv from the base interpreter (+ .venv.prev rollback), launcher
reference/opus5-5-videos/      MIT prompt gallery for render compositions (main only, export-ignore)
```

## Commands

```text
gate      python -m unittest discover -s tests          (counts: see its output)
versions  python scripts/check_versions.py
lint      uvx ruff@0.17.8 check src tests scripts forge_mcp.py      (CI pins the same)
install   powershell.exe -NoProfile -ExecutionPolicy Bypass -File Install.ps1   [-Rollback | -Uninstall]
doctor    videoforge doctor --json
real Whisper   set VIDEO_FORGE_SPEECH_WAV=<spoken clip>  (CaptionsRealTest)
real render    set VIDEO_FORGE_HYPER_PROJECT=starter | <project>  (HyperframesRealTest; 1-2 min)
release   docs/RELEASE.md
```

Logs: none kept; every command prints one JSON document; `VIDEOFORGE_DEBUG=1` adds a
traceback to an `internal_error`.

## Machine facts (2026-12-23)

FFmpeg 9.1 full build (libass present), yt-dlp 2026.12.06 (winget machine tool; the
2026.12.12 proof used the official release exe through `YTDLP_EXE`), Node v26,
Python 3.14. The AssetForge speech runtime is AssetForge's (it may be rebuilt there at
any time). HyperFrames 0.10.63 is installed globally (npm, `--ignore-scripts`); its headless Chrome is in the
user cache. Outside Video-Forge it updates itself when run in a terminal.

## Pins

`upstreams.json` declares every external dependency and the version last proven here;
the evidence per pin is in `docs/UPSTREAM-EVALUATIONS.md`. Check it with the update
watch (`upstream_watch.py validate .`).

## Open limits

- Real runs last done: Whisper captions and HyperFrames 0.10.63 on 2026-12-23, a network `fetch` on
  yt-dlp 2026.12.12 on 2026-12-17.
- HDR output (10-bit HEVC) is not offered; HDR sources are converted to SDR.

## Dead ends / traps

- `inspect`: bridging single changed frames inside a frozen span (to hide keyframe jumps) also hid
  text popping in: both change about 0.6 in one frame. Spans are split instead.
- A `STILL` threshold of 0.05 called a thin bar crossing a flat picture frozen.
- Fleet sweep releases must use this repo's release path (`docs/RELEASE.md`): the 0.3.2
  zip was built without `git archive`, so it carried `reference/`, a lowercase asset
  name (`video-forge-0.3.2.zip`; the companion glob is case-sensitive) and a lightweight
  tag, published before CI on the tag SHA finished. It is left as published.
- `hyperframes init` without `--skip-skills` installs skills into every agent skill folder. Use `compose`.
- HyperFrames `check` / `snapshot` started without `HYPERFRAMES_NO_WARM_CHECK=1` leave Node and Chrome
  running for 5 minutes, which locks the project folder and any `--output` folder.
- HyperFrames `snapshot --output DIR` deletes older `frame-*` files in DIR; its `render` exits 0 with a
  missing image unless `--no-best-effort`; its `check --strict` lets safe-area warnings pass.
- HyperFrames encodes while it captures with a below-normal-priority FFmpeg. With the CPU full it never ran
  (thread `Ready`, 0 s CPU after 11 minutes, all frames on disk). `hyperframes_env()` switches that off
  with `PRODUCER_` settings; a render that stands still at "Encoding video" is this, not the page.
- Start-up alone takes about a minute at 100 % load, and HyperFrames queues renders (`render.lock`).
- Machine load swings timing numbers by 5-10x; compare before/after interleaved in one
  process, never across runs.
- Absolute SSIM bars between two encodes break across FFmpeg builds (Ubuntu 0.9693 vs
  local 0.9713 against 0.97). Compare relatively.
- FFmpeg input seek (`-ss` before `-i`) on MPEG-TS with sparse keyframes can decode no
  video and still exit 0. `_encode` checks for a video stream and retries with
  output-side seek.
- Enabling code scanning's default setup needs `admin:repo_hook`; the repo uses the
  `codeql.yml` workflow instead.

## Next action

None open. `PLAN.md` lists new work when there is any.
