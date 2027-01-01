# SPDX-License-Identifier: GPL-3.0-or-later
# Install this self-contained application under the current Windows account.
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath($PSScriptRoot)
$target = [IO.Path]::GetFullPath((Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'Programs\auku_'))
if (Test-Path -LiteralPath $target) { throw "A copy already exists at $target. It has been left intact." }
$links = @(
    (Join-Path ([Environment]::GetFolderPath('Programs')) 'auku_.lnk'),
    (Join-Path ([Environment]::GetFolderPath('Desktop')) 'auku_.lnk')
)
foreach($file in $links) {
    if (Test-Path -LiteralPath $file) { throw "Existing shortcut left untouched at $file" }
}
$entries = Get-Content -LiteralPath (Join-Path $root 'App.json') -Raw | ConvertFrom-Json
function Get-AukuPath([string]$folder,[string]$name) {
    $path = [IO.Path]::GetFullPath((Join-Path $folder $name))
    if (-not $path.StartsWith(($folder + '\'), [StringComparison]::OrdinalIgnoreCase) -or $name.Contains(':')) {throw 'Unexpected application path'}
    return $path
}
foreach($entry in $entries) {
    $source = Get-AukuPath $root $entry.path
    if ((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash -ne $entry.sha256) {throw "Source mismatch at $source"}
}
$null = New-Item -ItemType Directory -Path $target
foreach($entry in $entries) {
    $src = Get-AukuPath $root $entry.path
    $dst = Get-AukuPath $target $entry.path
    $null = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dst))
    [IO.File]::Copy($src,$dst,$false)
    if ((Get-FileHash -LiteralPath $dst -Algorithm SHA256).Hash -ne $entry.sha256) {throw "Copy mismatch at $dst"}
}
$exe=Join-Path $target 'auku_.exe'
$shell = New-Object -ComObject WScript.Shell
foreach($file in $links) {
    $shortcut=$shell.CreateShortcut($file)
    $shortcut.TargetPath=$exe
    $shortcut.WorkingDirectory=$target
    $shortcut.IconLocation="$exe,0"
    $shortcut.Description='Chat with auku_ using nu_, local hardware or a chosen cloud service'
    $shortcut.Save()
    if ($shell.CreateShortcut($file).TargetPath -ne $exe) {throw 'Shortcut check failed'}
    Write-Output "Verified $file"
}
Write-Output "Installed and verified $($entries.Count) files at $target"
