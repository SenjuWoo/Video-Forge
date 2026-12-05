# Upstream evaluations (Video-Forge candidates)

The full 2026-12-05 candidate sweep — six direct candidates for AssetForge (Rapier,
pmndrs/postprocessing, transformers.js, meshoptimizer, Vite, Playwright) and the ten-item
editorial-video list — is recorded in AssetForge's `docs/UPSTREAM-EVALUATIONS.md`
("2026-12-05: candidate sweep"). This page keeps only the Video-Forge-relevant residue so
the two forges cannot drift into opposite claims.

| Project | Licence | Video-Forge position |
| --- | --- | --- |
| [FFmpeg Skill](https://github.com/kajisho5/ffmpeg-skill) | MIT | Closest prior art for the command shape (41 FFmpeg tools, machine-readable contract, MCP server). Reference only — not vendored, not installed. Video-Forge builds its six commands natively against the same FFmpeg provider. |
| [HyperFrames](https://github.com/heygen-com/hyperframes) | Apache-2.0 | **Candidate, not integrated.** HTML/CSS/JS → deterministic MP4, Node ≥22.19. Detected in `providers` (PATH only, never downloaded by detection). Adoption requires a smoke render in this forge first; overlaps AssetForge's teardown-film page→MP4 path, which stays AssetForge's. |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | Unlicense | **Optional provider** behind `fetch`. Not installed on the authoring machine at 0.1.0 (verified: `providers` reports unavailable, `fetch` exits 4). Install hint is printed; this forge never installs it itself. |
| [Claude Shorts](https://github.com/AgriciDaniel/claude-shorts) | MIT | Recipe reference for a future `shorts` extraction command (faster-whisper timings, Remotion captions, cursor tracking; Windows via WSL per its README). Not a dependency. |
| [Ghost Editor](https://github.com/kurbaitaev/ghost-editor) | MIT | Style-library reference for a future talking-head finish (19 styles, Mac-first). Not a dependency. |
| [Motion Skills](https://github.com/iart-ai/motion-skills) | MIT | Agent-skill companion (motion graphics / kinetic type). Read by agents in-session; never vendored into a runtime. |
| [Awesome Claude Video Skills](https://github.com/zhuyansen/awesome-claude-video-skills) | NOASSERTION | Reference list only. No detected licence → never vendored or redistributed. |
| [Three.js Skills](https://github.com/CloudAI-X/threejs-skills) | MIT | Agent-skill companion targeting three r186 (teardown's three 0.186.1). Relevant to AssetForge's img2threejs/teardown previews, recorded there. |
| [MotionClone](https://github.com/LPengYang/MotionClone) | none detected | **Rejected.** Research code, no licence detected, last push 2025-06. No licence → no vendoring. |
| [Whisper](https://github.com/openai/whisper) | MIT | Already runs inside AssetForge's `audio-speech` runtime (`whisper-large-v3-turbo`). Video-Forge detects that runtime read-only for future caption timings; it never builds a second copy. |

AssetForge-side verdicts (Rapier, postprocessing, transformers.js, Vite rejected;
meshoptimizer and Playwright already integrated through glTF-Transform and teardown)
live in AssetForge's sweep and are not restated here beyond this pointer.
