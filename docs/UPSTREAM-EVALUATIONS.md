# Upstream evaluations (Video-Forge candidates)

The full 2026-12-05 candidate sweep — six direct candidates for AssetForge (Rapier,
pmndrs/postprocessing, transformers.js, meshoptimizer, Vite, Playwright) and the ten-item
editorial-video list — is recorded in AssetForge's `docs/UPSTREAM-EVALUATIONS.md`
("2026-12-05: candidate sweep"). This page keeps only the Video-Forge-relevant residue so
the two forges cannot drift into opposite claims.

| Project | Licence | Video-Forge position |
| --- | --- | --- |
| [FFmpeg Skill](https://github.com/kajisho5/ffmpeg-skill) | MIT | Closest prior art for the command shape (41 FFmpeg tools, machine-readable contract, MCP server). Reference only — not vendored, not installed. Video-Forge builds its commands natively against the same FFmpeg provider. |
| [HyperFrames](https://github.com/heygen-com/hyperframes) | Apache-2.0 | **Adopted (0.2.0) as an optional detected provider behind `render`.** HTML/CSS/JS → deterministic MP4, Node ≥22.19 + FFmpeg + headless Chrome. Smoke 2026-12-05 (scratch folder outside the repo, `hyperframes@0.10.15`, npm tree 113 MB / 75 packages): a minimal authored composition rendered to a 14,465-byte 1280×720 H.264 MP4 in ~12 s, lint 0 errors, frame visually verified; first render downloads headless Chrome (~290 MB cache). Run through its Node entry point, never the npm `.cmd` shim; telemetry opted out for the child (`HYPERFRAMES_NO_TELEMETRY=1` unless user-set). Overlaps AssetForge's teardown-film page→MP4 path, which stays AssetForge's. Re-proven on 0.10.25, 0.10.46 and 0.10.49 (details in Git). Re-proven 2026-12-22 on `hyperframes@0.10.63` (release notes 0.10.50–0.10.63 searched for render, Node, Chrome, flag and removal changes: none touches `render --output --quality`, the entry point or Node ≥22.19; `render` brings in files from outside the project folder only for projects it knows as your own): scratch install, lint 0 errors, `videoforge render --quality draft` exit 0 in 10 s with the cached headless Chrome, `HyperframesRealTest` OK, frames checked with `videoforge inspect --sheet`. Upstream releases several times a day, so the pin is a floor (`range`). Its own `measure`, `diff` and `check` commands go deeper on compositions; `inspect` here needs only FFmpeg. A composition without a registered timeline needs `data-no-timeline` on its root; its linter says each render otherwise waits up to 45 s. Its `init` without `--skip-skills` installs skills into every agent skill folder it finds. Feature-by-feature verdicts: below. |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | Unlicense | **Optional provider** behind `fetch`. Installed on the authoring machine 2026-12-05 as a machine tool (winget `yt-dlp.yt-dlp` 2026.11.23; verdict recorded in the machine's SAFE-TOOLS.md) and `fetch` proven end-to-end on a small real URL. Re-proven 2026-12-17 on 2026.12.12 (release notes 2026.12.06 and 2026.12.12 read: no change to the options `fetch` passes; official `yt-dlp.exe` checked against the release's SHA2-256SUMS, used through `YTDLP_EXE`): `videoforge fetch` of a 127 KB CC0 WebM from Wikimedia Commons exit 0, file probed 640×480 VP9 2.9 s. Still optional in code: absent → exit 4 with the install hint; this forge never installs it itself. |
| [Claude Shorts](https://github.com/AgriciDaniel/claude-shorts) | MIT | Recipe reference for a future `shorts` extraction command (faster-whisper timings, Remotion captions, cursor tracking; Windows via WSL per its README). Not a dependency. |
| [Ghost Editor](https://github.com/kurbaitaev/ghost-editor) | MIT | Style-library reference for a future talking-head finish (19 styles, Mac-first). Not a dependency. |
| [Motion Skills](https://github.com/iart-ai/motion-skills) | MIT | Agent-skill companion (motion graphics / kinetic type). Read by agents in-session; never vendored into a runtime. |
| [Awesome Claude Video Skills](https://github.com/zhuyansen/awesome-claude-video-skills) | NOASSERTION | Reference list only. No detected licence → never vendored or redistributed. |
| [Three.js Skills](https://github.com/CloudAI-X/threejs-skills) | MIT | Agent-skill companion targeting three r186 (teardown's three 0.186.1). Relevant to AssetForge's img2threejs/teardown previews, recorded there. |
| [MotionClone](https://github.com/LPengYang/MotionClone) | none detected | **Rejected.** Research code, no licence detected, last push 2025-06. No licence → no vendoring. |
| [Whisper](https://github.com/openai/whisper) | MIT | Runs inside AssetForge's `audio-speech` runtime (`whisper-large-v3-turbo`). Since 0.2.0 `videoforge captions` detects that runtime read-only and runs its own timestamp worker inside its interpreter; it never builds a second copy. |
| Awesome Opus 5.5 Videos prompt gallery (vendored at `reference/opus5-5-videos/`, upstream main `dcceee1701`) | MIT | Reference material for `render` compositions: 703 prompts for code-written animation (HTML/Canvas/SVG/Three.js) with the videos they produced. Its licence file travels with the vendored copy. The earlier record `cb7d3c3` does not resolve upstream; on 2026-12-17 the vendored tree was compared with upstream main `92aee2f586` (707 files, byte-identical), so that commit is the pin. Re-vendored 2026-12-18 at `dcceee1701` (one commit ahead; it changes only `README.md`, adding a section that links the maintainers' other products, no prompt or data change): the upstream tarball at that commit and the vendored tree compared byte-identical (707 files). Held at that commit 2026-12-22: the three newer commits (`e6b86de9ec`) add advertising images and README links, no prompt or data change. Not runtime code, never executed or installed; excluded from release zips (main only, decided at 0.2.1) — see DECISIONS.md. |

## HyperFrames, feature by feature (2026-12-23, 0.10.63)

Installed with `npm install -g hyperframes@0.10.63 --ignore-scripts` (77 packages, no install script of its
own) and run on real pages. 0.10.63 is npm `latest`; release notes 0.10.51 to 0.10.63 listed.

| Feature | Verdict | Why |
| --- | --- | --- |
| `check` | Adopted: `videoforge check` | Finds what a render hides: missing files, clipped text, safe areas, contrast. Its own `--strict` let two safe-area warnings pass, so the forge counts warnings itself |
| `snapshot` | Adopted: `videoforge snapshot` | Frames in seconds instead of a render. It deletes older `frame-*` stills in its output folder, so it writes to a temporary one |
| `render` options | Adopted: fps, variables, part of the film, MOV/WebM with alpha | By default a missing image gives exit 0 and a hole in the picture; the forge passes `--no-best-effort` |
| Encoding during the capture | Switched off for the child | It uses a below-normal-priority FFmpeg. With the CPU full that process stayed at 0 s of CPU time for 11 minutes with all 90 frames on disk; encoding after the capture finished the same page under the same load in 137 s |
| `init` | Not used; `videoforge compose` instead | With `--skip-skills` it no longer touches agent folders (run in an empty home folder), but it writes its own `AGENTS.md`, `CLAUDE.md` and `npx` scripts into the project and loads GSAP from a CDN |
| Agent skills | Not installed | 11 folders that every agent would load, with a usage beacon and their own launcher; `docs/COMPOSITIONS.md` carries what this forge needs |
| Warm process, self-update, telemetry | Switched off for the child | `check` and `snapshot` left Node and Chrome running for 5 minutes with the project folder locked |
| `measure`, `diff`, `compare`, `timeline`, `keyframes` | Use directly when needed | Local and useful, but `inspect` covers finished clips with FFmpeg alone |
| `transcribe`, `tts`, `remove-background`, `media-use` | Not wrapped | Captions run on AssetForge's Whisper runtime; voices and images are other forges' work |
| `cloud`, `lambda`, `share`, `publish`, `auth` | Not wrapped | They upload; this forge uploads nothing |

AssetForge-side verdicts (Rapier, postprocessing, transformers.js, Vite rejected;
meshoptimizer and Playwright already integrated through glTF-Transform and teardown)
live in AssetForge's sweep and are not restated here beyond this pointer.
