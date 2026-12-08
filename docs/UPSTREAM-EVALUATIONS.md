# Upstream evaluations (Video-Forge candidates)

The full 2026-12-05 candidate sweep — six direct candidates for AssetForge (Rapier,
pmndrs/postprocessing, transformers.js, meshoptimizer, Vite, Playwright) and the ten-item
editorial-video list — is recorded in AssetForge's `docs/UPSTREAM-EVALUATIONS.md`
("2026-12-05: candidate sweep"). This page keeps only the Video-Forge-relevant residue so
the two forges cannot drift into opposite claims.

| Project | Licence | Video-Forge position |
| --- | --- | --- |
| [FFmpeg Skill](https://github.com/kajisho5/ffmpeg-skill) | MIT | Closest prior art for the command shape (41 FFmpeg tools, machine-readable contract, MCP server). Reference only — not vendored, not installed. Video-Forge builds its nine commands natively against the same FFmpeg provider. |
| [HyperFrames](https://github.com/heygen-com/hyperframes) | Apache-2.0 | **Adopted (0.2.0) as an optional detected provider behind `render`.** HTML/CSS/JS → deterministic MP4, Node ≥22.19 + FFmpeg + headless Chrome. Smoke 2026-12-05 (scratch folder outside the repo, `hyperframes@0.10.15`, npm tree 113 MB / 75 packages): a minimal authored composition rendered to a 14,465-byte 1280×720 H.264 MP4 in ~12 s, lint 0 errors, frame visually verified; first render downloads headless Chrome (~290 MB cache). Run through its Node entry point, never the npm `.cmd` shim; telemetry opted out for the child (`HYPERFRAMES_NO_TELEMETRY=1` unless user-set). Overlaps AssetForge's teardown-film page→MP4 path, which stays AssetForge's. Re-proven 2026-12-08 on `hyperframes@0.10.25` (scratch install, run through the project-local npm shim → Node entry): `render --quality draft` exit 0, 1920×1080 30 fps 10 s H.264. Caveat recorded: its `init` command installs six skills into every agent skill folder it finds — never run it for this forge. |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | Unlicense | **Optional provider** behind `fetch`. Installed on the authoring machine 2026-12-05 as a machine tool (winget `yt-dlp.yt-dlp` 2026.11.23; verdict recorded in the machine's SAFE-TOOLS.md) and `fetch` proven end-to-end on a small real URL. Still optional in code: absent → exit 4 with the install hint; this forge never installs it itself. |
| [Claude Shorts](https://github.com/AgriciDaniel/claude-shorts) | MIT | Recipe reference for a future `shorts` extraction command (faster-whisper timings, Remotion captions, cursor tracking; Windows via WSL per its README). Not a dependency. |
| [Ghost Editor](https://github.com/kurbaitaev/ghost-editor) | MIT | Style-library reference for a future talking-head finish (19 styles, Mac-first). Not a dependency. |
| [Motion Skills](https://github.com/iart-ai/motion-skills) | MIT | Agent-skill companion (motion graphics / kinetic type). Read by agents in-session; never vendored into a runtime. |
| [Awesome Claude Video Skills](https://github.com/zhuyansen/awesome-claude-video-skills) | NOASSERTION | Reference list only. No detected licence → never vendored or redistributed. |
| [Three.js Skills](https://github.com/CloudAI-X/threejs-skills) | MIT | Agent-skill companion targeting three r186 (teardown's three 0.186.1). Relevant to AssetForge's img2threejs/teardown previews, recorded there. |
| [MotionClone](https://github.com/LPengYang/MotionClone) | none detected | **Rejected.** Research code, no licence detected, last push 2025-06. No licence → no vendoring. |
| [Whisper](https://github.com/openai/whisper) | MIT | Runs inside AssetForge's `audio-speech` runtime (`whisper-large-v3-turbo`). Since 0.2.0 `videoforge captions` detects that runtime read-only and runs its own timestamp worker inside its interpreter; it never builds a second copy. |
| Awesome Opus 5.5 Videos prompt gallery (vendored at `reference/opus5-5-videos/`, commit `cb7d3c3`) | MIT | Reference material for `render` compositions: 703 prompts for code-written animation (HTML/Canvas/SVG/Three.js) with the videos they produced. Its licence file travels with the vendored copy. Not runtime code, never executed or installed; excluded from release zips (main only, decided at 0.2.1) — see DECISIONS.md. |

AssetForge-side verdicts (Rapier, postprocessing, transformers.js, Vite rejected;
meshoptimizer and Playwright already integrated through glTF-Transform and teardown)
live in AssetForge's sweep and are not restated here beyond this pointer.
