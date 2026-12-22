# Release path

The one way Video-Forge is released. Asset name `Video-Forge-X.Y.Z.zip` (the companion
glob `Video-Forge-*.zip` is case-sensitive), title `Video-Forge X.Y.Z`, annotated tag
`vX.Y.Z`. A mistake after publishing gets a new patch version: never move a published
tag, never `--clobber` a published asset.

1. **Version.** Patch for fixes, minor when behaviour or the CLI contract changes. Edit
   only `VERSION`, `pyproject.toml`, `src/videoforge/__init__.py` and a new top entry in
   `CHANGELOG.md` (`## X.Y.Z — YYYY-MM-DD`, then `### Added` / `### Changed` /
   `### Fixed`). Update `STATE.md` (version, known-good), `PLAN.md` (finished rows
   leave) and `QUALITY.md` in the same pass.
2. **Gate on the final tree** (any edit after a pass reruns it):

   ```text
   python -m unittest discover -s tests
   python scripts/check_versions.py
   uvx ruff@0.17.8 check src tests scripts forge_mcp.py
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File Install.ps1
   videoforge doctor --json
   ```

   From a pwsh 7 shell clear `PSModulePath` for the Windows PowerShell 5.1 child first
   (`$env:PSModulePath = ''`), or start it from cmd.
3. **Push `main`** and wait for `ci` (Ubuntu on Python 3.11 and 3.14, Windows on 3.14; the Windows
   leg also runs `Install.ps1` under PowerShell 5.1) and `codeql` to pass on that exact
   SHA (`gh run watch`). Check alerts: Dependabot, secret scanning and code scanning
   (`gh api repos/SenjuWoo/Video-Forge/code-scanning/alerts --jq length`).
4. **Tag** the green SHA: `git tag -a vX.Y.Z -m "Video-Forge X.Y.Z" <sha>` then
   `git push origin vX.Y.Z`. Never before CI is green.
5. **Build the asset** with Git, which honours `export-ignore` (`reference/` stays out):

   ```text
   TZ=UTC git archive --format=zip --prefix=Video-Forge-X.Y.Z/ vX.Y.Z -o dist/Video-Forge-X.Y.Z.zip
   cd dist && sha256sum Video-Forge-X.Y.Z.zip > SHA256SUMS
   ```

   Check: every entry starts with `Video-Forge-X.Y.Z/`, none contains `/reference/`
   (`tests/test_repo.py` asserts the same on every gate run).
6. **Publish:** `gh release create vX.Y.Z dist/Video-Forge-X.Y.Z.zip dist/SHA256SUMS
   --verify-tag --title "Video-Forge X.Y.Z" --notes-file <the CHANGELOG entry>`.
7. **Download it back** into an empty folder and verify: `gh release download vX.Y.Z -D
   <dir>`, then `sha256sum -c SHA256SUMS` there.
8. **Install on this PC** (the release ends here): pull the tag into the checkout, run
   `powershell.exe -NoProfile -ExecutionPolicy Bypass -File Install.ps1`, then confirm
   `videoforge --version` prints the new version from the PATH launcher and
   `videoforge doctor --json` is `PASS`. The installed runtime is the checkout itself
   (`.venv` holds a `.pth` to `src`), so installed equals source; there are no skill
   copies to sync. Record the evidence in `STATE.md` and `QUALITY.md`.

Keep `dist/` local (git-ignored): the newest zip plus one rollback.
