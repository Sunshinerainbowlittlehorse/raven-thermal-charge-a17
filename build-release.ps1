param(
    [string]$OutputDirectory = (Join-Path $PSScriptRoot 'dist')
)

$ErrorActionPreference = 'Stop'
$ModuleRoot = $PSScriptRoot
$PropPath = Join-Path $ModuleRoot 'module.prop'
if (-not (Test-Path -LiteralPath $PropPath -PathType Leaf)) {
    throw "module.prop not found: $PropPath"
}

$Properties = @{}
Get-Content -LiteralPath $PropPath | ForEach-Object {
    if ($_ -match '^([^=]+)=(.*)$') { $Properties[$Matches[1]] = $Matches[2] }
}
foreach ($Key in @('id', 'version')) {
    if (-not $Properties.ContainsKey($Key)) { throw "module.prop is missing '$Key'" }
}
if ($Properties['version'] -notmatch '^\d+\.\d+\.\d+$') {
    throw "version must be MAJOR.MINOR.PATCH: $($Properties['version'])"
}

# JSON syntax alone does not validate Pixel HAL hysteresis windows.
& python -B (Join-Path $ModuleRoot 'tools/validate_thermal.py')
if ($LASTEXITCODE -ne 0) {
    throw 'Thermal HAL configuration validation failed; refusing to build'
}

$Required = @(
    'META-INF/com/google/android/update-binary',
    'META-INF/com/google/android/updater-script',
    'customize.sh',
    'service.sh',
    'README.md',
    'system/vendor/etc/thermal_info_config.json',
    'system/vendor/etc/thermal_info_config_charge.json'
)
foreach ($RelativePath in $Required) {
    if (-not (Test-Path -LiteralPath (Join-Path $ModuleRoot $RelativePath) -PathType Leaf)) {
        throw "Required module file missing: $RelativePath"
    }
}

$OutputDirectory = [IO.Path]::GetFullPath($OutputDirectory)
New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
$ArchivePath = Join-Path $OutputDirectory "$($Properties['id'])-v$($Properties['version']).zip"
$StagePath = Join-Path $OutputDirectory ".stage-$($Properties['id'])"

try {
    if (Test-Path -LiteralPath $StagePath) {
        Remove-Item -LiteralPath $StagePath -Recurse -Force
    }
    New-Item -ItemType Directory -Path $StagePath -Force | Out-Null

    foreach ($RelativePath in $Required) {
        $SourcePath = Join-Path $ModuleRoot $RelativePath
        $DestinationPath = Join-Path $StagePath $RelativePath
        $DestinationDirectory = Split-Path -Parent $DestinationPath
        New-Item -ItemType Directory -Path $DestinationDirectory -Force | Out-Null
        Copy-Item -LiteralPath $SourcePath -Destination $DestinationPath
    }
    Copy-Item -LiteralPath $PropPath -Destination (Join-Path $StagePath 'module.prop')

    if (Test-Path -LiteralPath $ArchivePath) {
        Remove-Item -LiteralPath $ArchivePath -Force
    }
    Compress-Archive -Path (Join-Path $StagePath '*') -DestinationPath $ArchivePath -CompressionLevel Optimal
    Write-Output "Built $ArchivePath"
} finally {
    if (Test-Path -LiteralPath $StagePath) {
        Remove-Item -LiteralPath $StagePath -Recurse -Force
    }
}
