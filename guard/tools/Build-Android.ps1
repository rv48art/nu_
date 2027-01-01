# SPDX-License-Identifier: GPL-3.0-or-later
# Build the six Android apps offline. No installs, device access or system-wide changes.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Work,
    [Parameter(Mandatory)][string]$Gpgv,
    [string]$Inputs,
    [string]$AndroidSdk=$env:ANDROID_HOME,
    [string]$Jdk=$env:JAVA_HOME,
    [ValidateRange(1,12)][int]$Jobs=3,
    [switch]$Tests,
    [switch]$SpeechTests,
    [switch]$NewKey,
    [switch]$NoSign,
    [switch]$GuardOnly
)
$ErrorActionPreference='Stop'
function Test-NuExit([string]$Step){
    if($LASTEXITCODE -ne 0){throw "$Step failed with exit code $LASTEXITCODE"}
}
if($SpeechTests -and (!$Tests -or $GuardOnly -or $NoSign)){throw '-SpeechTests also requires -Tests and a signed Home build.'}
$source=Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$mobile=Join-Path $source 'mobile'
if(!$Inputs){$Inputs=Join-Path (Split-Path $source -Parent) 'build-inputs'}
if(!$Jdk -or !$AndroidSdk){throw 'Set JAVA_HOME and ANDROID_HOME first.'}
$sdk=(Get-Item -LiteralPath $AndroidSdk).FullName
$jdkPath=(Get-Item -LiteralPath $Jdk).FullName
$base=(Get-Item -LiteralPath $Inputs).FullName
$verify=(Get-Item -LiteralPath $Gpgv).FullName
$ndk=Join-Path $sdk 'ndk\28.1.13356709'
foreach($file in "$jdkPath\bin\javac.exe","$sdk\platforms\android-35\android.jar","$sdk\build-tools\35.0.1\aapt2.exe","$ndk\build\cmake\android.toolchain.cmake","$mobile\tools\Sign-Local.ps1","$base\termux\InRelease.latest","$base\guard\main.cvd"){
    if(!(Test-Path -LiteralPath $file -PathType Leaf)){throw "Missing $file"}
}
if($NoSign -and $NewKey){throw 'Choose either unsigned preparation or a new signing identity'}
$root=[IO.Path]::GetFullPath($Work)
if($root -match '[;]' -or $root -eq [IO.Path]::GetPathRoot($root)){throw 'Use a dedicated build directory'}
if(!(Test-Path -LiteralPath $root)){[void][IO.Directory]::CreateDirectory($root)}
$marker=Join-Path $root '.nu-android-build'
if(!(Test-Path -LiteralPath $marker)){
    if(@(Get-ChildItem -LiteralPath $root -Force).Count){throw 'The first build needs an empty work directory'}
    [IO.File]::WriteAllText($marker,'nu_ Home and Guard / v1')
}
if([IO.File]::ReadAllText($marker) -ne 'nu_ Home and Guard / v1'){throw 'Wrong build directory'}
$before=@{}
foreach($key in 'PATH','JAVA_HOME','ANDROID_HOME','ANDROID_SDK_ROOT','ANDROID_USER_HOME','HOME','TEMP','TMP'){
    $before[$key]=[Environment]::GetEnvironmentVariable($key,'Process')
}
Push-Location -LiteralPath $root
try {
    $env:JAVA_HOME=$jdkPath
    $env:ANDROID_HOME=$sdk
    $env:ANDROID_SDK_ROOT=$sdk
    $env:ANDROID_USER_HOME="$root\android"
    $env:HOME="$root\home"
    $env:Path="$jdkPath\bin;"+$env:Path
    $env:TMP="$root\tmp"
    $env:TEMP=$env:TMP
    foreach($d in $env:ANDROID_USER_HOME,$env:HOME,$env:TMP){[void][IO.Directory]::CreateDirectory($d)}
    & python -ISB -c "import sys; sys.exit(0 if sys.version_info>=(3,14) else 1)"
    Test-NuExit 'Python 3.14 check'
    & python -ISB "$PSScriptRoot\native.py" $root "$base\termux" "$base\guard" $verify
    Test-NuExit 'Guard packages and native runtime'
    if(!$GuardOnly){
        & python -ISB "$PSScriptRoot\home_inputs.py" "$base\home" $root
        Test-NuExit 'Home inputs'
        $cm="$root\tools\cmake\data\bin\cmake.exe"
        $ninja="$root\tools\ninja-1.13.0.data\scripts\ninja.exe"
        foreach($abi in 'arm64-v8a','x86_64'){
            $p=Join-Path $root $abi
            & $cm -S "$mobile\native" -B $p -G Ninja "-DCMAKE_MAKE_PROGRAM=$ninja" "-DCMAKE_TOOLCHAIN_FILE=$ndk\build\cmake\android.toolchain.cmake" "-DANDROID_ABI=$abi" -DANDROID_PLATFORM=android-28 -DANDROID_STL=c++_static -DCMAKE_BUILD_TYPE=Release "-DLLAMA_SOURCE=$root\llama"
            Test-NuExit "Configure $abi"
            & $cm --build $p --target auku --parallel $Jobs
            Test-NuExit "auku_ $abi"
        }
        $test=Join-Path $root 'java-tests'
        [void][IO.Directory]::CreateDirectory($test)
        $src=Join-Path $mobile 'src\art\nu\home'
        & "$jdkPath\bin\javac.exe" --release 8 -encoding UTF-8 -d $test "$src\Nu.java" "$src\Machine.java" "$src\Learn.java" "$mobile\tests\NuTest.java"
        Test-NuExit 'Compiler tests'
        & "$jdkPath\bin\java.exe" -Xmx192m '-Dfile.encoding=UTF-8' -cp $test art.nu.home.NuTest $mobile
        Test-NuExit 'Language and classifier'
    }
    if($NoSign){Write-Output 'Native libraries ready. APK packaging was omitted.';return}
    if($NewKey){& "$mobile\tools\Sign-Local.ps1" -Work $root -NewKey}
    if(!$GuardOnly){
        if($SpeechTests){& "$mobile\tools\Speech-Fixtures.ps1" -Work $root}
        & "$mobile\tools\Sign-Local.ps1" -Work $root
        if($Tests){& "$mobile\tools\Sign-Local.ps1" -Work $root -Tests}
        & "$source\phone\tools\Sign-Local.ps1" -Work $root -Target all -Tests:$Tests
        & "$source\oidar\tools\Sign-Local.ps1" -Work $root -Tests:$Tests
    }
    & "$PSScriptRoot\Sign-Local.ps1" -Work $root
    if($Tests){& "$PSScriptRoot\Sign-Local.ps1" -Work $root -Tests}
    Write-Output "Signed packages in $root\out"
} finally {
    Pop-Location
    foreach($key in $before.Keys){[Environment]::SetEnvironmentVariable($key,$before[$key],'Process')}
}
