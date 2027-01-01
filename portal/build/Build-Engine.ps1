# SPDX-License-Identifier: GPL-3.0-or-later
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Work,[Parameter(Mandatory)][string]$Ndk,[Parameter(Mandatory)][string]$CMake,[Parameter(Mandatory)][string]$Ninja)
$ErrorActionPreference='Stop'
$root=(Get-Item -LiteralPath $Work).FullName
$source=Join-Path $root 'engine-source'
& python -ISB "$PSScriptRoot\setup_engine.py" $root
if($LASTEXITCODE){throw 'Verify RVVM source'}
$engine=(Get-Item -LiteralPath "$PSScriptRoot\..\engine").FullName
$env:SOURCE_DATE_EPOCH='1797811200'
$toolchain=Join-Path $Ndk 'build\cmake\android.toolchain.cmake'
if(!(Test-Path -LiteralPath $toolchain)){throw 'Use Android NDK r28b'}
foreach($abi in @('arm64-v8a','x86_64')){
 $out=Join-Path $root "portal-$abi"
 $log=Join-Path $root "configure-$abi.log"
 & $CMake -G Ninja -B $out -S $engine "-DCMAKE_TOOLCHAIN_FILE=$toolchain" "-DCMAKE_MAKE_PROGRAM=$Ninja" "-DRVVM_ROOT=$source" "-DANDROID_ABI=$abi" -DANDROID_PLATFORM=android-29 -DANDROID_STL=c++_static -DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON -DCMAKE_BUILD_TYPE=Release *> $log
 if($LASTEXITCODE){Get-Content $log -Tail 16;throw "Configure $abi"}
 & $CMake --build $out --target nuportal --parallel 3 *>> $log
 if($LASTEXITCODE){Get-Content $log|Select-String 'error:|FAILED:'|Select-Object -First 4|ForEach-Object {$_.Line.Substring(0,[Math]::Min(192,$_.Line.Length))};throw "Compile $abi"}
 $lib=Join-Path $out 'libnuportal.so'
 $readelf=Join-Path $Ndk 'toolchains\llvm\prebuilt\windows-x86_64\bin\llvm-readelf.exe'
 $records=& $readelf -W -l -d $lib
 if($LASTEXITCODE){throw 'ELF readback'}
 if(@($records|Where-Object {$_ -match '^\s*LOAD\s+' -and $_ -notmatch '0x4000\s*$'}).Count){throw "Missing 16 KiB alignment $abi"}
 if(!($records -match 'GNU_RELRO') -or !($records -match 'BIND_NOW') -or ($records -match 'GNU_STACK.*RWE')){throw 'Check native hardening'}
 $records|Select-String 'NEEDED|GNU_STACK'
 Get-FileHash -LiteralPath $lib|ForEach-Object {$abi+' '+$_.Hash.ToLowerInvariant()}
}
