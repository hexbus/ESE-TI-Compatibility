# SPDX-FileCopyrightText: 2026 hexbus
# SPDX-License-Identifier: Apache-2.0
#
# Build the 16 KiB ESE compatibility core from source.
#   .\build-ese.ps1 -Grom 994agrom.bin -Xas99 ..\xdt99\xas99.py
param(
    [Parameter(Mandatory = $true)][string]$Grom,
    [Parameter(Mandatory = $true)][string]$Xas99,
    [string]$Python = "python"
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$src = Join-Path $root "src"
$tools = Join-Path $root "tools"
$build = Join-Path $root "build"
New-Item -ItemType Directory -Force -Path $build | Out-Null

function Invoke-Step {
    & $Python @args
    if ($LASTEXITCODE -ne 0) { throw "Build step failed: $args" }
}

$helper = Join-Path $build "joystick-row-mask.bin"
$core = Join-Path $build "ese-core-16k.bin"
Invoke-Step $Xas99 -b -R -X -o $helper (Join-Path $src "joystick_row_mask.a99")
Invoke-Step (Join-Path $tools "extract_ti_title_assets.py") $Grom $build --joystick-helper $helper
Invoke-Step (Join-Path $tools "make_tutor_logo_asset.py") (Join-Path $build "tutor-tomy-logo.bin")
Invoke-Step $Xas99 -B -R -X -L (Join-Path $build "ese-core-16k.lst") -o $core (Join-Path $src "shim_post.a99")
Invoke-Step (Join-Path $tools "verify_post_image.py") $core
Get-FileHash -Algorithm SHA256 $core | Format-List Hash, Path
