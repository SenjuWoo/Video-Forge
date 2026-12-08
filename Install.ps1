#requires -Version 5.1
<#
Stages a repo-local .venv for Video-Forge using a .pth file (no network install,
stdlib only) and verifies the CLI. Keeps the previous environment (.venv.prev)
when the new one passes; -Rollback swaps the two.

  Install.ps1            build or rebuild .venv (Python 3.11+ from PATH or the py launcher)
  Install.ps1 -Rollback  swap .venv with .venv.prev
  Install.ps1 -Uninstall remove what this installer created inside this folder

Set VIDEOFORGE_PYTHON to a python.exe to choose the interpreter explicitly.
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
$swap = Join-Path $Root '.venv.swap'
Write-Host "Video-Forge $Version installer"
Write-Host "root: $Root"

# Rename with a short retry: right after a folder rename, Windows (indexer, Defender) can
# hold a handle on the venv for a moment and the next rename fails with "access denied".
function Rename-WithRetry([string]$path, [string]$newName) {
    for ($i = 1; $i -le 20; $i++) {
        try { Rename-Item -LiteralPath $path -NewName $newName -ErrorAction Stop; return }
        catch { if ($i -eq 20) { throw } ; Start-Sleep -Milliseconds 250 }
    }
}

if ($Uninstall) {
    foreach ($item in $venv, $stage, $previous, $swap) {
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
    if (Test-Path -LiteralPath $swap) { Remove-Item -LiteralPath $swap -Recurse -Force }
    if (Test-Path -LiteralPath $venv) { Rename-WithRetry $venv '.venv.swap' }
    Rename-WithRetry $previous '.venv'
    if (Test-Path -LiteralPath $swap) { Rename-WithRetry $swap '.venv.prev' }
    & (Join-Path $venv 'Scripts\python.exe') -m videoforge --version
    if ($LASTEXITCODE -ne 0) { throw "rolled-back environment failed its self-check" }
    Write-Host "rolled back (the replaced environment is now .venv.prev; run -Rollback again to undo)"
    exit 0
}

function Test-Python([string]$exe, [string[]]$prefix) {
    try {
        & $exe @prefix -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" 2>$null
        return ($LASTEXITCODE -eq 0)
    } catch { return $false }
}

# Interpreter: VIDEOFORGE_PYTHON (a decision), else `python` if it is 3.11+, else `py -3`.
$python = $null; $prefix = @()
if ($env:VIDEOFORGE_PYTHON) {
    if (-not (Test-Python $env:VIDEOFORGE_PYTHON @())) { throw "VIDEOFORGE_PYTHON ($env:VIDEOFORGE_PYTHON) is not Python 3.11+" }
    $python = $env:VIDEOFORGE_PYTHON
} else {
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd -and (Test-Python $cmd.Source @())) { $python = $cmd.Source }
    elseif ((Get-Command py -ErrorAction SilentlyContinue) -and (Test-Python 'py' @('-3'))) { $python = 'py'; $prefix = @('-3') }
}
if (-not $python) { throw "Python 3.11+ not found (install it, e.g. winget install Python.Python.3.14, or set VIDEOFORGE_PYTHON)" }

if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage -Recurse -Force }
& $python @prefix -m venv $stage
if ($LASTEXITCODE -ne 0) { throw "venv creation failed" }
$stagePython = Join-Path $stage 'Scripts\python.exe'
$sitePackages = & $stagePython -c "import site; print(site.getsitepackages()[-1])"
if ($LASTEXITCODE -ne 0 -or -not $sitePackages) { throw "could not locate site-packages in the staged venv" }
$srcPath = Join-Path $Root 'src'
# UTF-8 without BOM: Python reads .pth files as UTF-8, and a non-ASCII root must survive
[System.IO.File]::WriteAllText((Join-Path $sitePackages.Trim() 'videoforge-src.pth'), "$srcPath`n", (New-Object System.Text.UTF8Encoding $false))

& $stagePython -m videoforge --version
if ($LASTEXITCODE -ne 0) {
    Remove-Item -LiteralPath $stage -Recurse -Force
    throw "staged environment failed its self-check; previous .venv untouched"
}

if (Test-Path -LiteralPath $venv) {
    if (Test-Path -LiteralPath $previous) { Remove-Item -LiteralPath $previous -Recurse -Force }
    Rename-WithRetry $venv '.venv.prev'
}
Rename-WithRetry $stage '.venv'
& (Join-Path $venv 'Scripts\python.exe') -m videoforge doctor --json | Select-Object -First 5
Write-Host "installed: .\videoforge.cmd doctor --json"
