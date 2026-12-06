# State

- **Version:** 0.2.1 (published; presentation patch on 0.2.0, runtime unchanged)
- **Milestone:** 0.2.1 makes the tagged README present the demo the way GitHub
  renders it (animated GIF, MP4 kept for download) and settles the vendored
  prompt gallery as main-only reference material (excluded from the release
  zip). 0.2.0 added captions (AssetForge Whisper runtime, read-only) and
  HTML-to-MP4 render (HyperFrames, optional provider), proved fetch
  end-to-end, published the forge to GitHub, and presented it with a rendered
  demo video
- **Active task:** none (0.2.1 released; see Next action for backlog)
- **Current revision:** tag `v0.2.1` = `500f41c9802d2be875871471e1252872f7a68c8b`
  (release commit `d139cae` + QUALITY.md assessment commit); earlier tag
  `v0.2.0` = `fbc643f5b960de62f8f17acf5d576113beba8218`. This evidence commit
  sits directly on the tag. CI green on the tagged SHA (run 47599030867,
  8/8 matrix jobs).
- **Last known-good:** tag `v0.2.1` (`500f41c`); public https://github.com/SenjuWoo/Video-Forge
- **Build/run:** gate `python -m unittest discover -s tests`; versions
  `python scripts/check_versions.py`; `videoforge doctor --json`; installer
  `Install.ps1`; launcher `videoforge.cmd`. Logs: none kept — every command
  prints one JSON document.

## Completed

- Baseline re-verified 2026-12-05 at `403fc8e`: `videoforge doctor --json`
  exit 0 (FFmpeg PASS; yt-dlp/HyperFrames then absent, Whisper runtime present);
  full gate 12 tests OK exit 0.
- **Captions (0.2.0):** `videoforge captions SRC OUT.srt [--format srt|vtt]
  [--language en]` — FFmpeg extracts 16 kHz mono, Video-Forge's own
  `captions_worker.py` runs inside AssetForge's speech runtime interpreter
  (whisper-large-v3-turbo, chunk timestamps), shared `gpu.lock` taken; absent
  runtime exits 4 with hint `assetforge audio-setup speech`; never builds a
  second runtime. Real proof: a spoken clip generated locally with AssetForge
  `audio-voice` (kokoro TTS, exit 0) muxed to MP4, then `captions` exit 0 →
  exact transcript in 3 segments (00:00:00,000–00:00:05,580), VTT pass exit 0.
  Unit tests cover formatting and the exit 3/4 paths without the GPU runtime;
  the real-Whisper test runs only when `VIDEO_FORGE_SPEECH_WAV` names a clip.
- **yt-dlp (machine tool):** installed via winget (`yt-dlp.yt-dlp` 2026.11.23,
  SAFE-TOOLS verdict recorded; forge code unchanged and still optional).
  `fetch` proven end-to-end exit 0 on MDN's CC0 sample
  (`interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4`):
  downloaded 1,128,375 bytes, H.264 960×540, 5.055 s, probed by ffprobe and
  `videoforge info`. (An earlier candidate URL returned HTTP 403 from its host
  and was replaced — the exit 6 path behaved correctly.)
- **HyperFrames smoke + `render` (0.2.0):** from a scratch folder outside the
  repo, `hyperframes@0.10.15` (npm, 75 packages, 113 MB tree) linted a minimal
  authored composition clean (0 errors) and rendered it in ~12 s to a
  14,465-byte 1280×720 30 fps 3.0 s H.264 MP4; an extracted frame was visually
  verified to show the authored title. First-render headless-Chrome cache
  ~290 MB sits with the provider. Adopted as an optional detected provider
  behind `videoforge render PROJECT OUT.mp4` (HYPERFRAMES_EXE decision;
  npm `.cmd` shim never launched — its Node entry point is run directly;
  telemetry opted out for the child unless user-set). Proven end-to-end:
  `render ... --quality draft --json` exit 0 with probe fields in the report.
- **Docs/decisions:** DECISIONS.md 0.2.0 entry; UPSTREAM-EVALUATIONS rows for
  HyperFrames (adopted), yt-dlp (installed/proven), Whisper (captions);
  README/CHANGELOG updated; PLAN rows V-07–V-10 complete.
- **Presentation (0.2.0):** README rebuilt around a real demo — a 9 s HTML title
  composition rendered through `videoforge render` itself (1280×720, 30 fps, H.264,
  92,571 bytes), committed as `docs/presentation/demo.mp4` with three extracted
  stills (title card, mid-reveal, final frame) as the gallery; frames visually
  inspected (one text-wrap defect found, fixed, re-rendered). Badges, quick start,
  commands table and contract sections; no machine paths or personal data.
- **Published (0.2.0):** public repo `SenjuWoo/Video-Forge` (MIT). Commits:
  `81f0094` (0.2.0 tree) → `a834a87` (CI flake fix) → `0078a5a` (registration) →
  `fbc643f` (presentation). CI converged green on each pushed SHA via
  `Wait-External.ps1`: run 47561864423 @ `a834a87e`, run 47562479214 @ `0078a5a5`,
  run 47564549745 @ `fbc643f5` (8/8 matrix jobs each). Tag `v0.2.0` (annotated)
  resolves to `fbc643f5…`. Release https://github.com/SenjuWoo/Video-Forge/releases/tag/v0.2.0
  assets: `Video-Forge-0.2.0.zip` (369,815 bytes, sha256
  `77a1dc98ad1947ff5e0ae88a70659b6393378f78373169b1e5ea02d260adabc8`) +
  `SHA256SUMS`, built with `git archive` from the tag; downloaded back after
  publish and verified (hash match vs SHA256SUMS and the GitHub asset digest,
  40 entries incl. demo video and CI workflow).
- **Registration:** companion `repo` set to the GitHub URL and install kind
  corrected to `release_zip` (`Video-Forge-*.zip` + `SHA256SUMS`; the authored
  `git_checkout` kind was invalid and had been masked by the null repo).
  `companion_registry.py --verify` now reports `video-forge INSTALLED_UNVERIFIED`;
  `app_paths.py --fix` wrote the `videoforge` launcher (verified by name in a
  fresh PATH: `videoforge doctor --json` PASS, `--version` 0.2.0); PROJECTS.md
  Video-Forge row updated with the published URL and version.
- **Security gate at release:** Dependabot open = 0 and secret-scanning open = 0
  (verified via `Get-GitHubFlags.ps1` and the direct alerts endpoints at
  `fbc643f`). **Code scanning NOT_CONFIGURED:** default setup was never enabled
  on this repo and cannot be enabled with the current token (needs
  `admin:repo_hook`; PUT returns 404), so its alert count is unknown, not zero.
  The operator directed the release to proceed ("make a release too"), so this
  is recorded here rather than silently passed. Social-preview upload also
  NOT_TESTED (same scope 404; settable in repo Settings → General → Social preview).
- **Post-0.2.0 on main (2026-12-05, not in the v0.2.0 release zip):**
  README now embeds the demo the way GitHub renders it (`27a93bf`, then the
  animated `docs/presentation/demo.gif` at `87464df` — repo MP4s do not play
  inline on GitHub); `cb7d3c3` vendors the MIT `awesome-opus5-5-videos`
  prompt gallery under `reference/opus5-5-videos/` as inspiration material
  for `render` compositions (licence file retained; decision recorded in
  `DECISIONS.md`). CI green on `cb7d3c3` (run 47588703156).
- **0.2.1 release call (2026-12-06): cut now, presentation-only.** Runtime
  diff since `v0.2.0` is empty (`src/`, `tests/`, workflows, installer,
  pyproject apart from the version string). Gallery audit: 707 tracked
  files, 1,675,403 bytes — 703 `prompts/*.md` + gallery `README.md` +
  `LICENSE` (MIT, `Copyright (c) 2026 yihui-dev`, intact) +
  `data/videos.json` (813,423 bytes, parses as a 703-entry list) +
  `.gitignore` (`.DS_Store` only); no executable/runtime code, and no
  `src/`/`scripts/`/`tests/` reference to `reference/`. Presentation
  audit: `demo.gif` 54,174 bytes, 640×360, GIF89a, 108 frames at 12 fps
  (9 s, matching the 1280×720/270-frame MP4); README GIF embed and MP4
  download link both resolve (local paths exist; GitHub URLs return 200);
  a mid-demo GIF frame was extracted and visually verified legible.
  Packaging decision (supersedes the former open question): the gallery
  stays on main only and is excluded from release zips via
  `git archive … -- . ':(exclude)reference'`; runtime/presentation/tests
  ship. See DECISIONS.md 2026-12-06.
- **Published (0.2.1):** commits `d139cae` (version/decision) → `500f41c`
  (QUALITY.md assessment, verdict usable-with-gaps, assessed at `d139cae`;
  the push hook required it). Pushed, then CI converged green on the exact
  tagged SHA `500f41c9802d2be875871471e1252872f7a68c8b` (run 47599030867,
  8/8 matrix jobs success; check-runs 9/9 incl. dependency graph).
  Repo inbox clear at the tag: open PRs 0, issues 0, Dependabot alerts 0,
  secret-scanning alerts 0 (direct alerts endpoints + repo_inbox.py);
  code-scanning still NOT_CONFIGURED (404 `no analysis found`, needs
  `admin:repo_hook` — unchanged from 0.2.0, count unknown not zero).
  Tag `v0.2.1` (annotated) resolves to `500f41c…` (verified locally, via
  `gh api …/commits/v0.2.1`, and via `ls-remote`). Release
  https://github.com/SenjuWoo/Video-Forge/releases/tag/v0.2.1 assets:
  `Video-Forge-0.2.1.zip` (421,453 bytes, sha256
  `d1e9c8bd902ed57c813f081c642b553b50f393cbda49f5b8d243f7e6cdbc4f66`) +
  `SHA256SUMS`, built twice with `TZ=UTC git archive --format=zip
  --prefix=Video-Forge-0.2.1/ v0.2.1 -- . ':(exclude)reference'`
  (byte-identical rebuilds), downloaded back after publish and verified
  byte-identical to the local build (hash matches SHA256SUMS and the
  GitHub asset digest). Zip listing: 42 entries, gallery
  `reference/` absent, `docs/presentation/demo.gif` + `demo.mp4` present,
  `VERSION` inside reads 0.2.1 — the stated inclusion decision holds.
- **Re-verified 2026-12-06:** `python -m unittest discover -s tests` → 22 tests
  OK (2 skipped: the gated real-Whisper and fetch-with-yt-dlp tests),
  `scripts/check_versions.py` exit 0 (re-run after the 0.2.1 bump:
  `versions agree: 0.2.1`; `--version` prints `videoforge 0.2.1`),
  `videoforge doctor --json` PASS exit 0.
  Doctor reports yt-dlp WARNING only in shells whose PATH snapshot predates
  the winget install: `yt-dlp.exe` 2026.11.23 runs directly from its winget
  package dir, which is on the user PATH (verified 2026-12-06).
- **NOT_TESTED:** captions/render on long or multi-speaker footage (proofs are
  single short clips); HyperFrames compositions beyond the authored demo/smoke
  (no media/animation assets exercised); `fetch` against YouTube or other
  extractor sites (proof used a direct-media URL); AGENTS.md refresh for the
  new commands (host write-protection still blocks that edit — the approval
  prompt timed out again on 2026-12-06; README/DECISIONS/code docstrings
  carry it); code-scanning alerts and social
  preview (scope above).

- 0.1.0 (2026-12-05): created from scratch as a local-Git repo (no remote, not published). Boundary decision with AssetForge recorded in both `DECISIONS.md` files and AssetForge's `docs/VIDEO.md`: AssetForge keeps asset-video (loops, retimes, timecode, frames); Video-Forge finishes clips for viewers. Candidate evidence: AssetForge `docs/UPSTREAM-EVALUATIONS.md` 2026-12-05 sweep (16 projects: 6 direct + 10 editorial), condensed in this forge's `docs/UPSTREAM-EVALUATIONS.md`.
- Commands: `doctor`, `providers`, `info`, `loudness`, `reframe` (crop/pad to 9:16/16:9/1:1), `export` (shorts/reels/youtube presets, loudness measured before/after), `fetch` (yt-dlp ingest, exit 4 when absent — the state on this machine at creation; verified by test). Stdlib only, Python 3.11+, H.264 yuv420p +faststart output.
- Providers are detected read-only (FFmpeg required; yt-dlp/Node/Whisper-runtime/HyperFrames optional). The Whisper runtime is AssetForge's — detected via its marker, never modified or rebuilt here.
- Evidence: `python -m unittest discover -s tests` → 12 tests OK (~2.4 s) with real FFmpeg 9.1 runs on a generated testsrc2+sine clip: info, loudness measurement, reframe crop 1080x1920, reframe pad 1080x1080, export shorts with after-loudness within 3 LU of -14, CLI missing-input exit 3, fetch-without-yt-dlp exit 4, doctor status. `Install.ps1` staged `.venv` and `videoforge.cmd doctor --json` via PowerShell returned PASS exit 0 (V-05). Tagged `v0.1.0` at `7bb4ab2`. Not yet run: any real-footage export, HyperFrames (candidate only).

## Next action

None for 0.2.1 — released (evidence above). Backlog (PLAN.md): enable
code-scanning default setup when the token gains `admin:repo_hook` (or
via repo Settings), then query alerts to zero; set the
social-preview image in repo Settings; prove captions/render on longer
footage when a real clip needs them. The `reference/opus5-5-videos/`
release-zip question is decided (2026-12-06): main only, excluded from
release zips — see DECISIONS.md.
