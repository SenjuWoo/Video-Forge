# Plan

Live table: pending and active rows only. Finished rows leave at their release's
evidence step; `CHANGELOG.md`, `DECISIONS.md` and git are the archive.

## 0.3.3 — agent contract and release hygiene (2026-12-15)

| ID | Task | Status | Verify | Evidence |
| --- | --- | --- | --- | --- |
| VF-R1 | Publish 0.3.3 through `docs/RELEASE.md`: push, CI + CodeQL green on the exact SHA, alerts, annotated tag, `git archive` zip `Video-Forge-0.3.3.zip` + SHA256SUMS, title `Video-Forge 0.3.3`, download back + `sha256sum -c`, Install.ps1, doctor PASS | pending (release stage) | `gh release download v0.3.3` + `sha256sum -c`; zip has no `/reference/`, prefix `Video-Forge-0.3.3/`; `git cat-file -t v0.3.3` = tag | local archive built from the final tree and scanned (see STATE) |
| VF-D1 | STATE/PLAN/QUALITY/CHANGELOG/companion at current truth; completed 0.3.0 rows and audit block archived | done, leaves at VF-R1 | `python scripts/check_versions.py` | 0.3.3 records written this pass |
| VF-A1 | `plan` never routes to plan/capabilities; synonyms + concrete `next`; 13 empty help strings filled | done, leaves at VF-R1 | `python -m unittest tests.test_agent_contract` | routing table test (8 requests) and no-empty-help test pass |
| VF-A2 | AGENTS.md true and tested: plan/capabilities first in cold start, `capabilities --full` real, stderr rule stated as implemented, release pointer | done, leaves at VF-R1 | `python -m unittest tests.test_repo tests.test_agent_contract` | envelope test (exit 2, stderr empty, runnable `next`), AGENTS < 6 KB, CLAUDE.md = `@AGENTS.md` |
| VF-L1 | `forge_mcp.py` linted in CI and the gate (E501 ignored for the shared template) | done, leaves at VF-R1 | `uvx ruff@0.17.6 check src tests scripts forge_mcp.py` | all checks passed |
| VF-S1 | CodeQL workflow (python, actions) | done locally, proven at VF-R1 | `gh run list -w codeql -L 1`; code-scanning alerts count | first run happens on push |
| VF-P1 | ProvidersTest probes all providers once (setUpClass); FFmpeg-only tests probe FFmpeg only | done, leaves at VF-R1 | `python -m unittest discover -s tests --durations 10` | ProvidersTest out of the slowest list |
| VF-26 | Real-network `fetch` re-proof on one small CC0 URL (last live run 0.2.0; argv unit-tested since) | pending (owner: authorize the download) | `videoforge fetch -- <url> <dir> --json` exit 0, file probed | NOT RUN |
| VF-27 | Real Whisper captions and HyperFrames render re-run at 0.3.3 (gated tests) | pending (AssetForge speech runtime may be rebuilding; HyperFrames not installed machine-wide) | `VIDEO_FORGE_SPEECH_WAV=<clip> python -m unittest tests.test_videoforge.CaptionsRealTest`; same for `HyperframesRealTest` | NOT RUN this pass |
