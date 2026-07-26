param(
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$projectRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")).Path
$policyPath = Join-Path $projectRoot "release_policy.json"

if (-not (Test-Path -LiteralPath $policyPath -PathType Leaf)) {
    throw "VideoMaker2 release policy is missing. Refusing to guess which build to run."
}

$policy = Get-Content -LiteralPath $policyPath -Raw | ConvertFrom-Json
$minimumVersion = [version]$policy.minimum_release_version
$blockedBefore = [datetimeoffset]::Parse($policy.blocked_before)
$valid = @()

foreach ($release in $policy.known_good_releases) {
    $executable = [IO.Path]::GetFullPath((Join-Path $projectRoot $release.executable))
    if (-not $executable.StartsWith($projectRoot, [StringComparison]::OrdinalIgnoreCase)) {
        continue
    }
    if (-not (Test-Path -LiteralPath $executable -PathType Leaf)) {
        continue
    }

    $releaseDir = Split-Path -Parent $executable
    $buildInfoCandidates = @(
        (Join-Path $releaseDir "_internal\build_info.json"),
        (Join-Path $releaseDir "build_info.json")
    )
    $buildInfoPath = $buildInfoCandidates | Where-Object {
        Test-Path -LiteralPath $_ -PathType Leaf
    } | Select-Object -First 1
    if (-not $buildInfoPath) {
        continue
    }

    $build = Get-Content -LiteralPath $buildInfoPath -Raw | ConvertFrom-Json
    if (
        [version]$build.version -lt $minimumVersion -or
        [datetimeoffset]::Parse($build.built_at) -lt $blockedBefore -or
        [string]$build.version -ne [string]$release.version -or
        [string]$build.build_id -ne [string]$release.build_id
    ) {
        continue
    }

    $valid += [pscustomobject]@{
        executable = $executable
        version = [string]$build.version
        build_id = [string]$build.build_id
        built_at = [datetimeoffset]::Parse($build.built_at)
    }
}

$selected = $valid | Sort-Object -Property built_at -Descending | Select-Object -First 1
if (-not $selected) {
    throw "No approved current VideoMaker2 release was found. The stale April snapshot will not be launched."
}

if ($DryRun) {
    $selected | ConvertTo-Json -Compress
    exit 0
}

Write-Host ("Starting VideoMaker2 {0} (build {1})" -f $selected.version, $selected.build_id)
Start-Process -FilePath $selected.executable `
    -ArgumentList @("--mode", "web", "--open-browser") `
    -WorkingDirectory $projectRoot
