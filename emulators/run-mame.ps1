# SPDX-FileCopyrightText: 2026 hexbus
# SPDX-License-Identifier: Apache-2.0
#
# Start an ESE image and a Tanam cartridge image in an ordinary MAME download.
#   .\run-mame.ps1 -Mame C:\mame\mame.exe -Ese ese.bin -Cart blasto-w27c512.bin
# Anything after these options is passed to MAME, for example: -window
param(
    [Parameter(Mandatory = $true)][string]$Mame,
    [Parameter(Mandatory = $true)][string]$Ese,
    [Parameter(Mandatory = $true)][string]$Cart,
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$MameOptions
)
$ErrorActionPreference = "Stop"
$mamePath = (Resolve-Path -LiteralPath $Mame).Path
$cartPath = (Resolve-Path -LiteralPath $Cart).Path
$image = [IO.File]::ReadAllBytes((Resolve-Path -LiteralPath $Ese).Path)
if ($image.Length -ne 16384 -and $image.Length -ne 65536) {
    throw "The ESE image is $($image.Length) bytes; expected 16384 or 65536."
}
if ((Get-Item -LiteralPath $cartPath).Length -ne 65536) {
    throw "The cartridge image must be 65536 bytes."
}

# MAME loads the Pyuuta BIOS as one 32 KiB file. Only the first 16 KiB is ESE code.
$roms = Join-Path $PSScriptRoot "roms"
New-Item -ItemType Directory -Force -Path (Join-Path $roms "pyuuta") | Out-Null
$bios = New-Object byte[] 32768
for ($i = 16384; $i -lt 32768; $i++) { $bios[$i] = 0xFF }
[Array]::Copy($image, $bios, 16384)
[IO.File]::WriteAllBytes((Join-Path $roms "pyuuta\tomy29.7"), $bios)

$saved = $env:TANAM_CART
$env:TANAM_CART = $cartPath
Push-Location (Split-Path -Parent $mamePath)
try {
    & $mamePath pyuuta -rompath $roms -autoboot_delay 0 `
        -autoboot_script (Join-Path $PSScriptRoot "tanam.lua") @MameOptions
} finally {
    Pop-Location
    $env:TANAM_CART = $saved
}
