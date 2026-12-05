# Workspace ownership

- Project root: `.` (this file's directory; one owner shared by every agent).
- Project name: `Video-Forge` (command `videoforge`).
- Active source: `.` — the repository root is the source. No version-stamped source snapshots; Git commits and tags carry releases.
- Versioning: SemVer. `VERSION` and `CHANGELOG.md` are the record; current version is `0.2.0`.
- Repository: GitHub `SenjuWoo/Video-Forge` (public, created 2026-12-05 at the operator's instruction).
- Publication: public MIT on GitHub; release archives on GitHub Releases (tag per release).
- Sibling boundary: AssetForge (`Tools\Ai tools\Asset-Forge`) owns asset-video (loops, retimes, timecode, frames for atlases). Video-Forge owns editorial finishing (reframe, loudness, platform exports, ingest). Each detects the other's providers read-only; neither writes into the other.
- Read-only inputs: AssetForge's speech runtime under `~/.assetforge/audio` (Whisper), detected never modified; FFmpeg/ffprobe and yt-dlp are external programs called by argument list.
- State/output: `.venv/`, `.venv.prev/`, build artifacts and downloaded footage are local and git-ignored. Generated/downloaded media is never committed.
- Recovery: Git history plus the last green commit/tag; `Install.ps1` stages a new `.venv` and keeps `.venv.prev`; `videoforge doctor` reports provider state.
