# Plan

Live table: pending and active rows only. Finished rows leave at their release's
evidence step; `CHANGELOG.md`, `DECISIONS.md` and git are the archive.

## Open (after 0.3.3)

| ID | Task | Status | Verify | Evidence |
| --- | --- | --- | --- | --- |
| VF-26 | Real-network `fetch` re-proof on one small CC0 URL (last live run 0.2.0; argv unit-tested since) | pending (owner: authorize the download) | `videoforge fetch -- <url> <dir> --json` exit 0, file probed | NOT RUN |
| VF-27 | Real Whisper captions and HyperFrames render re-run at 0.3.3 (gated tests) | pending (AssetForge speech runtime may be rebuilding; HyperFrames not installed machine-wide) | `VIDEO_FORGE_SPEECH_WAV=<clip> python -m unittest tests.test_videoforge.CaptionsRealTest`; same for `HyperframesRealTest` | NOT RUN at 0.3.3 release |
