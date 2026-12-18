# Plan

Live table: pending and active rows only. Finished rows leave at their release's
evidence step; `CHANGELOG.md`, `DECISIONS.md` and git are the archive.

## Open (after 0.3.4)

| ID | Task | Status | Verify | Evidence |
| --- | --- | --- | --- | --- |
| VF-27 | Real Whisper captions re-run (gated test; HyperFrames half re-proven 2026-12-17 on 0.10.46, network fetch on yt-dlp 2026.12.12) | pending (AssetForge speech runtime is AssetForge's and may be rebuilding) | `VIDEO_FORGE_SPEECH_WAV=<clip> python -m unittest tests.test_videoforge.CaptionsRealTest` | NOT RUN since 0.3.1 |
