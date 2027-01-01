# SPDX-License-Identifier: GPL-3.0-or-later
[CmdletBinding()]
param([Parameter(Mandatory)][string]$FFmpeg,[Parameter(Mandatory)][string]$Source,[Parameter(Mandatory)][string]$Out)
$ErrorActionPreference='Stop'
# Input is the media/original directory in the Portal 0.2.2 release.
[void][IO.Directory]::CreateDirectory($Out)
foreach($id in 'Type45','PhoneApps44b','Web44','Launch44b'){
    $clip=Join-Path $Source "$id.mp4"
    $dest=Join-Path $Out "$id.mp4"
    if(!(Test-Path -LiteralPath $clip -PathType Leaf) -or (Test-Path -LiteralPath $dest)){throw 'Use original recordings and a fresh destination'}
    & $FFmpeg -nostdin -loglevel error -n -xerror -threads 2 -i $clip -map 0:v:0 -vf 'setpts=(PTS-STARTPTS)/2,fps=24,scale=648:1440:flags=lanczos,tpad=stop_mode=clone:stop_duration=1' -an -map_metadata -1 -c:v libx264 -preset veryfast -crf 16 -pix_fmt yuv420p -threads 2 -movflags +faststart $dest
    if($LASTEXITCODE){throw 'Recording encode'}
    & $FFmpeg -nostdin -loglevel error -xerror -threads 2 -i $dest -map 0:v:0 -f null -
    if($LASTEXITCODE){throw 'Video decode'}
    (Get-FileHash -LiteralPath $dest).Hash.ToLowerInvariant()+'  '+(Split-Path -Leaf $dest)
}
