# Decisions

Policy choices that outlive one release. Newest first.

## 2026-12-23 — 0.5.0

- **HyperFrames stays a provider behind our contract, not a skill pack.** Any agent that can run a command
  or speak MCP gets the same four commands; nothing is written to an agent's skill folder. What was
  adopted, left alone or refused is in `docs/UPSTREAM-EVALUATIONS.md`.
- **A render with a hole in it is a failure.** `render` fails when a file did not load; `--allow-missing`
  opts out. `check --strict` counts every warning, whatever HyperFrames' own flag does.
- **`check` FAIL is exit 5 with a normal answer,** as `doctor` FAIL is: the run worked, the page did not pass.
  Exit 6 stays for a provider that broke.
- **The starter uses CSS animation only.** No library, no CDN, no script timeline: the page names nothing on the network.
- **A provider leaves nothing running.** HyperFrames' warm process is switched off: it saves seconds per
  check and costs a locked project folder.
- **A render finishes on a busy computer.** HyperFrames' encode-while-capturing is switched off, because its
  low-priority encoder can wait forever for a turn. This costs a little time on an idle computer; the user's own
  `PRODUCER_` settings win.
- `hyperframes init` is allowed with `--skip-skills` (supersedes "never", 2026-12-08); `compose` replaces it.

## 2026-12-22 — 0.4.0

- **`inspect` measures, it does not judge.** Every finding is a number with a time; a hold or a
  silence may be intended, so nothing fails on one. Thresholds are constants with their reason in
  `inspection.py`. "Frozen" compares neighbouring frames, so one line of text popping in ends the span.
- **Output stays SDR H.264; HDR is converted, never relabelled.** SDR white is 203 nits (ITU-R
  BT.2408); the mobius curve is the identity up to half of it, so skin keeps its level. Measured
  on a grey ramp: exact up to 155/235, white at 212. Hable, the common recipe, darkened mid-tones.
- **A preset never shrinks what the platform serves.** `youtube` picks the largest tier the source
  fills; the vertical platforms stay at 1080 wide.

## 2026-12-17 — 0.3.4

- **External dependencies are declared in `upstreams.json`** and each pin moves only
  with a run that proves it (the evidence goes to `docs/UPSTREAM-EVALUATIONS.md`).
  This pass: ruff 0.17.8 (CI and every documented lint command), HyperFrames 0.10.46
  and yt-dlp 2026.12.12 re-proven by real runs; both stay optional providers this forge
  never installs.
- **The vendored prompt gallery is pinned to upstream main `92aee2f586`.** The commit
  recorded at vendoring (`cb7d3c3`, entry of 2026-12-05 below) does not resolve
  upstream; the vendored tree is byte-identical to `92aee2f586`, so no files changed.
  The gallery stays a snapshot: when upstream main moves, re-vendor and move the pin.

## 2026-12-15 — 0.3.3

- **`--json` keeps stderr empty on failure.** The fleet contract wants one envelope and
  nothing else when an agent asked for JSON; the plain stderr line (AssetForge's
  behaviour) stays for calls without `--json`. The envelope gains `fix` and `next`;
  `error.hint` keeps its meaning.
- **Compact JSON off a terminal**, indented on one: agents get small documents, people
  get readable ones. Listings stay under 8 KB by default (tested); `capabilities --full`
  is the everything view.
- **`plan` routes, it does not describe.** `plan` and `capabilities` are never candidates;
  per-command synonyms and the concrete next line live in `cli.ROUTES` beside the parser.
- **One release path: `docs/RELEASE.md`.** The 0.3.2 asset was built outside it
  (carried `reference/`, lowercase name, lightweight tag). It is left as published (its
  hash stays valid; the gallery is MIT and harmless); 0.3.3 is cut through the path.
- **Venvs come from the base interpreter** (`sys._base_executable`), and the launchers
  run Python with `-P`.
- Assumptions carried from the 0.3.0 plan: this machine's FFmpeg 9.1 is the reference and
  CI's FFmpeg may differ in loudness decimals, so tests assert tolerances; platform shapes
  are Shorts/Reels/TikTok 1080×1920, YouTube 1920×1080, Instagram feed 1080×1350 (4:5),
  -14 LUFS integrated, -1.5 dBTP.

## 2026-12-08 — 0.3.0

- **Geometry comes from the decoded frame, not the probe.** Crop/pad/blur are
  filtergraph expressions over `iw`/`ih` after FFmpeg's autorotation, with SAR
  normalised first. ffprobe's stored size stays in `info` (`width`/`height`) and the
  displayed size is added (`display_width`/`display_height`) — existing keys keep
  their meaning.
- **Two-pass linear loudness by default in `export`.** The before-measurement the
  report always took is fed back as loudnorm's `measured_*`/`offset` with
  `linear=true`; the LRA target is raised to the measured range so a wide mix is not
  pushed into dynamic mode. FFmpeg still falls back to dynamic when linear gain would
  break the -1.5 dBTP ceiling, and the report says which ran. No extra decode pass.
- **Captions default to shaped cues** (42 chars × 2 lines, ≤ 7 s), the common
  subtitle reading standard; `--max-chars 0` restores one cue per Whisper segment.
  The `segments` key now carries the shaped cues.
- **Burn-in runs libass from a scratch working directory** holding a copy of the
  caption file as `captions.<ext>`: no drive letter, space or quote ever reaches the
  filtergraph, so no escaping layer to get wrong.
- **Usage errors are JSON.** argparse's `error()` raises the forge's `UsageError`;
  `--help`/`--version` stay text. An unexpected exception becomes
  `internal_error`/exit 6 (`VIDEOFORGE_DEBUG=1` prints the traceback).
- **Hot path resolves providers by path only.** A broken FFmpeg now surfaces as the
  real run's error (exit 6) instead of a pre-flight exit 4; doctor still runs every
  version probe (in parallel).
- **Never run `hyperframes init` for this forge.** Smoke-testing 0.10.25 showed
  `init` silently installs six skills into every agent skill folder it can find
  (Claude, Codex-style `.agents`, Copilot, Gemini) — 36 folders plus a lock file on
  the test machine, removed again. Compositions are written by hand.
- **Second opinion.** The local Backroom model (Qwen3-14B) reviewed the raw media
  source unprompted by the audit's findings: 2 of its 10 claims were valid and
  already found (non-MP4 suffix; silent overwrite), 8 were checked and rejected.

## 2026-12-06 — 0.2.1

- **Cut v0.2.1 now as a presentation-only patch.** The runtime is identical
  to 0.2.0 (`src/`, `tests/`, `pyproject.toml`, installer and workflows have
  no diff since `v0.2.0`); the user-visible change is that the tagged
  README now embeds the demo as an animated GIF, which GitHub renders,
  instead of relying on a repo MP4. Holding would leave the `v0.2.0` tag
  snapshot presenting the demo the way GitHub cannot play for no saving —
  the patch is docs/presentation only and the release zip proves it.
- **The vendored prompt gallery does not ship in the release zip.** It stays
  on `main` as reference material; release zips are built with
  `git archive … -- . ':(exclude)reference'`, so `reference/` is excluded
  while runtime, presentation assets (including `demo.gif`) and tests are
  in. Its MIT licence file travels with the vendored copy in the repo.
  Future releases inherit this exclusion unless this entry is superseded.

## 2026-12-05 — post-0.2.0 (main, unreleased)

- **The awesome-opus5-5-videos prompt gallery is vendored as reference
  material** under `reference/opus5-5-videos/` (MIT, yihui-dev; its licence
  file travels with it; commit `cb7d3c3`). The 703 prompts are HTML/Canvas/
  SVG/Three.js animation recipes — the same medium `render` turns into MP4 —
  so an agent authoring a composition can study proven prompts in-repo. It
  is never executed, imported or installed; release-zip inclusion was
  decided at 0.2.1 (2026-12-06, above): excluded from the zip, main only.
- **README demo presentation:** GitHub does not play repo-committed MP4s
  inline, so the demo is embedded as an animated GIF
  (`docs/presentation/demo.gif`, commits `27a93bf`/`87464df`) with the MP4
  kept in-repo for download.

## 2026-12-05 — 0.2.0

- **`captions` ships on AssetForge's Whisper runtime, read-only.** Video-Forge detects
  the installed speech runtime (interpreter + marker) and runs its own worker
  (`captions_worker.py`) inside that interpreter to get chunk timestamps — AssetForge's
  worker returns text only, and captions are timings. No second runtime is ever built;
  absent runtime → exit 4 with the `assetforge audio-setup speech` hint. Caption runs
  take the shared `gpu.lock` beside the runtime so they never share the GPU with an
  AssetForge audio job.
- **HyperFrames is adopted as an optional detected provider behind `render`.** Smoke
  evidence (2026-12-05, scratch folder outside the repo, never vendored):
  `hyperframes@0.10.15` via npm (75 packages, 113 MB tree) rendered a minimal authored
  composition (1280×720, 3 s, one timed text clip) to a 14,465-byte H.264 MP4 in ~12 s;
  lint 0 errors; the extracted frame was visually verified. First render downloads
  headless Chrome (~290 MB cache) — that weight sits with the provider the user chose
  to install, while the forge itself stays stdlib-only, which is the "few dependencies"
  bar. The npm `.cmd` shim is never launched; the CLI's `bin/hyperframes.mjs` entry is
  run through Node. Telemetry opt-out (`HYPERFRAMES_NO_TELEMETRY=1`) is passed to the
  child unless the user set it. Revisit if a future HyperFrames version breaks the
  entry-point layout or the render CLI contract.
- **yt-dlp stays optional in code.** It was installed on the authoring machine as a
  machine tool (winget, 2026.11.23) and `fetch` proven end-to-end, but nothing in the
  forge installs it; absent → exit 4 with the hint, as at 0.1.0.
- **Published to GitHub at 0.2.0** (MIT, the repo's existing licence). Earlier
  "local Git only" posture superseded by the operator's publishing instruction.

## 2026-12-05 — 0.1.0

- **Editorial video is a separate forge from AssetForge.** AssetForge keeps asset-video
  (loops, retimes, timecode, frames); Video-Forge finishes clips for viewers (reframe,
  loudness, platform exports, ingest). The split is by output, recorded on both sides
  (AssetForge `DECISIONS.md` / `docs/VIDEO.md`). The forges share providers by detection
  only — no shared code copy, no shared installs.
- **Same CLI contract as AssetForge.** One JSON document on stdout, exit codes
  0/2/3/4/5/6, a set provider variable is a decision, providers are detected and called
  never installed. An agent that knows one forge's surface knows the other's.
- **Standard library only, Python 3.11+.** No Pillow, no numpy: probing and finishing go
  through FFmpeg/ffprobe, which is the one required provider.
- **H.264 yuv420p +faststart output, even dimensions.** The portable intersection every
  platform player accepts; loudness single-pass `loudnorm` to the preset target, verified
  by measuring the output again and reporting before/after.
- **yt-dlp is an optional detected provider, never installed by this forge.** `fetch`
  exits 4 with the install hint when it is absent (the state on this machine at 0.1.0).
- **Local Git only until publication is requested.** No remote exists yet; finishing the
  code does not authorize creating one.
