# State

Current truth only. Release history: `CHANGELOG.md` + git tags. Open work: `PLAN.md`.
Release steps: `docs/RELEASE.md`.

- **Goal:** editorial video finishing for coding agents: probe, reframe, loudness,
  platform exports, captions (timed + burned in), thumbnails, HTML-to-MP4 renders,
  yt-dlp ingest; one JSON document per command, stdlib-only Python 3.11+.
- **Version:** 0.3.6, annotated tag `v0.3.6` @ `4e57721`. Public repo
  https://github.com/SenjuWoo/Video-Forge (MIT).
- **Last known-good:** `v0.3.6` @ `4e57721` (2026-12-18; `26c9bed`, HyperFrames 0.10.49
  re-proven and the prompt gallery re-vendored at `dcceee1701`, + the quality record),
  released through `docs/RELEASE.md`: `ci` 8/8 (run 50413767849) and `codeql` (run
  50413767870) green on that SHA; open alerts Dependabot 0, code scanning 0, secret
  scanning 0. Asset `Video-Forge-0.3.6.zip` (sha256 `1d74e768...88ae1ce`, 50 entries,
  no `reference/`) downloaded back, `sha256sum -c` OK and byte-identical to the local
  `git archive`. Local gate @ `26c9bed`: full suite 72 OK (1 env-gated skip: real
  Whisper; `HyperframesRealTest` ran on 0.10.49), `check_versions`, ruff clean.
  Installed from the tag with `Install.ps1` (5.1, PSModulePath cleared) exit 0; PATH
  `videoforge --version` 0.3.6; `doctor --json` PASS (hyperframes WARNING: not
  installed machine-wide). Installed runtime = source (`.venv` `.pth` to `src`); no
  skill copies. Rollback `v0.3.5`.
  Update watch: 0 pending after this release (hyperframes 0.10.49, gallery `dcceee1701`).

## Map

```text
src/videoforge/cli.py          argparse (usage errors -> JSON), dispatch, error envelope (fix/next),
                               ROUTES (plan synonyms + next lines), capabilities [NAME|--full]
src/videoforge/agent.py        capabilities/plan generated from the parser; meta commands never routed
src/videoforge/media.py        probe/info, loudness (two-pass), shape_filter (in-graph geometry),
                               _encode (atomic, mapped), reframe, export, burn, thumbnail, fetch, render
src/videoforge/captions.py     Whisper runtime orchestration, gpu.lock, cue shaping, SRT/VTT
src/videoforge/captions_worker.py   runs INSIDE AssetForge's speech runtime (never imports us)
src/videoforge/providers.py    provider records (parallel doctor), path-only hot-path resolvers
forge_mcp.py                   opt-in stdio MCP bridge (fleet template; only the FORGE block is ours)
tests/test_videoforge.py       lavfi fixtures (rotated, anamorphic, silent, audio-only, sparse-keyframe TS)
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
real render    set VIDEO_FORGE_HYPER_PROJECT=<project> + HYPERFRAMES_EXE  (HyperframesRealTest)
release   docs/RELEASE.md
```

Logs: none kept; every command prints one JSON document; `VIDEOFORGE_DEBUG=1` adds a
traceback to an `internal_error`.

## Machine facts (2026-12-18)

FFmpeg 9.1 full build (libass present), yt-dlp 2026.12.06 (winget machine tool; the
2026.12.12 proof used the official release exe through `YTDLP_EXE`), Node v26,
Python 3.14. The AssetForge speech runtime is AssetForge's (it may be rebuilt there at
any time). HyperFrames is not installed machine-wide; 0.10.49 was installed in a
scratch folder only (headless Chrome already in its user cache).

## Pins

`upstreams.json` declares every external dependency and the version last proven here;
the evidence per pin is in `docs/UPSTREAM-EVALUATIONS.md`. Check it with the update
watch (`upstream_watch.py validate .`).

## Open limits

- Real Whisper captions not re-run since 0.3.1: PLAN VF-27. (Real-network `fetch` and
  a HyperFrames render were re-proven on yt-dlp 2026.12.12 (2026-12-17) and
  HyperFrames 0.10.49 (2026-12-18).)

## Dead ends / traps

- Fleet sweep releases must use this repo's release path (`docs/RELEASE.md`): the 0.3.2
  zip was built without `git archive`, so it carried `reference/`, a lowercase asset
  name (`video-forge-0.3.2.zip`; the companion glob is case-sensitive) and a lightweight
  tag, published before CI on the tag SHA finished. It is left as published.
- `hyperframes init` installs six skills into every agent skill folder it finds. Write
  compositions by hand.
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

None pending in code. Owner-gated re-proof: PLAN VF-27 (real Whisper captions on
AssetForge's speech runtime).
