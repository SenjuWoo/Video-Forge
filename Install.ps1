#requires -Version 5.1
<#
Stages a repo-local .venv for Video-Forge using a .pth file (no network install,
stdlib only) and verifies the CLI. Keeps the previous environment (.venv.prev)
when the new one passes, swaps it back on -Rollback.

  Install.ps1            build or rebuild .venv
  Install.ps1 -Rollback  swap .venv with .venv.prev
  Install.ps1 -Uninstall remove what this installer created inside this folder
#>
[CmdletBinding()]
param(
    [switch]$Rollback,
    [switch]$Uninstall
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Version = (Get-Content -LiteralPath (Join-Path $Root 'VERSION') -Raw).Trim()
$venv = Join-Path $Root '.venv'
$stage = Join-Path $Root '.venv.new'
$previous = Join-Path $Root '.venv.prev'
Write-Host "Video-Forge $Version installer"
Write-Host "root: $Root"

if ($Uninstall) {
    foreach ($item in $venv, $stage, $previous) {
        if (Test-Path -LiteralPath $item) {
            Remove-Item -LiteralPath $item -Recurse -Force
            Write-Host "removed $item"
        }
    }
    Write-Host "uninstalled (source and downloaded footage untouched)"
    exit 0
}

if ($Rollback) {
    if (-not (Test-Path -LiteralPath $previous)) { throw "no previous environment to roll back to (.venv.prev missing)" }
    if (Test-Path -LiteralPath $venv) { Remove-Item -LiteralPath $venv -Recurse -Force }
    Rename-Item -LiteralPath $previous -NewName '.venv'
    & (Join-Path $venv 'Scripts\python.exe') -m videoforge --version
    Write-Host "rolled back"
    exit 0
}

$python = (Get-Command python -ErrorAction Stop).Source
if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage -Recurse -Force }
& $python -m venv $stage
if ($LASTEXITCODE -ne 0) { throw "venv creation failed" }
$stagePython = Join-Path $stage 'Scripts\python.exe'
$sitePackages = & $stagePython -c "import site; print(site.getsitepackages()[0])"
if ($LASTEXITCODE -ne 0 -or -not $sitePackages) { throw "could not locate site-packages in the staged venv" }
$srcPath = Join-Path $Root 'src'
Set-Content -LiteralPath (Join-Path $sitePackages.Trim() 'videoforge-src.pth') -Value $srcPath -Encoding Ascii

& $stagePython -m videoforge --version
if ($LASTEXITCODE -ne 0) {
    Remove-Item -LiteralPath $stage -Recurse -Force
    throw "staged environment failed its self-check; previous .venv untouched"
}

if (Test-Path -LiteralPath $venv) {
    if (Test-Path -LiteralPath $previous) { Remove-Item -LiteralPath $previous -Recurse -Force }
    Rename-Item -LiteralPath $venv -NewName '.venv.prev'
}
Rename-Item -LiteralPath $stage -NewName '.venv'
& (Join-Path $venv 'Scripts\python.exe') -m videoforge doctor --json | Select-Object -First 5
Write-Host "installed: .\videoforge.cmd doctor --json"
