[CmdletBinding()]
param(
    [switch]$Execute,
    [string]$OutputDirectory = "secrets/repository-recovery"
)

$ErrorActionPreference = "Stop"

if (-not $Execute) {
    Write-Host "Dry-run only. Rotate exposed credentials and notify collaborators first."
    Write-Host "Re-run with -Execute to create a private bundle and cleaned mirror."
    exit 0
}

if (-not (Get-Command git-filter-repo -ErrorAction SilentlyContinue)) {
    throw "git-filter-repo is required. Install it in the trusted maintenance environment first."
}

$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$recoveryRoot = Join-Path $projectRoot $OutputDirectory
$backupDirectory = Join-Path $recoveryRoot "backup"
$cleanMirror = Join-Path $recoveryRoot "cleaned.git"

New-Item -ItemType Directory -Force -Path $backupDirectory | Out-Null

$timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$bundlePath = Join-Path $backupDirectory "pre-rewrite-$timestamp.bundle"

Push-Location $projectRoot
try {
    git bundle create $bundlePath --all
    if ($LASTEXITCODE -ne 0) { throw "Failed to create the private repository bundle." }

    if (Test-Path $cleanMirror) {
        throw "Clean mirror already exists at $cleanMirror. Move it aside after verifying its purpose."
    }

    git clone --mirror . $cleanMirror
    if ($LASTEXITCODE -ne 0) { throw "Failed to create the local mirror." }
}
finally {
    Pop-Location
}

Push-Location $cleanMirror
try {
    git filter-repo --force --invert-paths `
        --path config.toml `
        --path config.toml.backup `
        --path True `
        --path node_modules `
        --path frontend/node_modules `
        --path frontend/build `
        --path backend/static `
        --path piper/models `
        --path Kilo `
        --path-glob "*.map" `
        --path-glob "*.pyc" `
        --path-glob "__pycache__/**"
    if ($LASTEXITCODE -ne 0) { throw "git-filter-repo failed." }

    git fsck --full
    if ($LASTEXITCODE -ne 0) { throw "The cleaned mirror failed git fsck." }

    $remainingConfigCommits = git rev-list --all --objects -- config.toml
    if ($remainingConfigCommits) {
        throw "Historic config.toml entries remain after filtering. Do not publish this mirror."
    }
}
finally {
    Pop-Location
}

Write-Host "Cleaned mirror created at: $cleanMirror"
Write-Host "Private recovery bundle created at: $bundlePath"
Write-Host "Do not push until a secret scan passes and collaborators confirm the coordinated rewrite window."
