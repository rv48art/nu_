# Windows launch helper for a disposable nu_ OS Linux session.
# Use .\Try-Linux.ps1 -CheckOnly to check the selected disc without starting it.
[CmdletBinding()]
param(
    [ValidateSet('Open','Hardware')][string]$Edition='Open',
    [ValidateSet('Secure','UEFI','BIOS')][string]$Firmware='Secure',
    [switch]$Internet,
    [switch]$Light,
    [switch]$Mute,
    [switch]$CheckOnly,
    [switch]$CheckTools
)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
function Get-NuReleaseFile([string]$FileName) {
    $Item=Get-Item -LiteralPath $FileName -Force
    if($Item.PSIsContainer -or ($Item.Attributes -band [IO.FileAttributes]::ReparsePoint)){
        throw 'Expected an ordinary release file.'
    }
    return $Item
}
function Confirm-NuFile([string]$FileName,[string]$Expected) {
    $File=Get-NuReleaseFile $FileName
    if($Expected -cnotmatch '^[0-9a-f]{64}$' -or
       (Get-FileHash -LiteralPath $File.FullName -Algorithm SHA256).Hash -ne $Expected){
        throw "The recorded SHA-256 does not match $($File.Name). The virtual machine has not started."
    }
}
function Confirm-NuRuntime([string]$Folder,[string]$Ledger) {
    Confirm-NuFile $Ledger '0215556d0bd6e95eddd8a32ed43532d8c727b3862c7a95c7eaffe05adad78d07'
    $Expected=@{}
    foreach($Line in [IO.File]::ReadLines($Ledger)){
        if($Line -cmatch '^([a-f0-9]{64})  Linux Desktop/runtime/(.+)$'){
            if($Expected.ContainsKey($Matches[2])){throw 'Repeated runtime entry.'}
            $Expected.Add($Matches[2],$Matches[1])
        }
    }
    if($Expected.Count -ne 390){throw 'The Windows virtual machine kit is incomplete.'}
    $Dirs=New-Object 'System.Collections.Generic.Stack[string]'
    $Dirs.Push($Folder)
    while($Dirs.Count -gt 0){
        $Here=$Dirs.Pop()
        $Dir=Get-Item -LiteralPath $Here -Force
        if(!$Dir.PSIsContainer -or ($Dir.Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'Invalid runtime directory.'}
        foreach($Item in Get-ChildItem -LiteralPath $Here -Force){
            if($Item.PSIsContainer){$Dirs.Push($Item.FullName);continue}
            $Key=$Item.FullName.Substring($Folder.Length+1).Replace('\','/')
            if(!$Expected.ContainsKey($Key)){throw "Unexpected file in the runtime kit at $Key."}
            Confirm-NuFile $Item.FullName $Expected[$Key]
            [void]$Expected.Remove($Key)
        }
    }
    if($Expected.Count){throw 'Missing Windows virtual machine files.'}
    Write-Output 'All 390 Windows runtime files matched their recorded SHA-256 values.'
}
$Parent=Split-Path -LiteralPath (Split-Path -LiteralPath $PSScriptRoot)
$Previous=Join-Path $Parent '2.0-rc4-security1'
$Kit=Join-Path $Previous 'Linux Desktop\runtime'
$Player=Join-Path $Kit 'qemu\qemu-system-x86_64.exe'
$BiosDir=Join-Path $Kit 'qemu\share'
if($PSScriptRoot.Contains(',') -or
   $PSScriptRoot -notmatch '^[a-zA-Z]:\\'){throw 'Use a local path without commas.'}
Write-Output 'Reading the Windows virtual machine kit...'
Confirm-NuRuntime $Kit (Join-Path $Previous 'SHA256SUMS')
if($CheckTools){return}
if($Edition -eq 'Hardware'){
    $Disc='nu_OS_2.1-RC4_Hardware_amd64.iso'
    $Digest='29c7ee8933a102ea22580a3c233d940ef1684a13121543e69be773b68c6cafc8'
    $Length=5767888896L
} else {
    $Disc='nu_OS_2.1-RC4_Open_amd64.iso'
    $Digest='96aeb95a557f5a33256cc717c1f35b31fd022b26b7ebe760ae72b09b6f03a6ff'
    $Length=5264179200L
}
$Image=Join-Path (Join-Path $PSScriptRoot 'Images') $Disc
Write-Output "Checking $Disc. Allow time for the whole disc to be read."
if((Get-NuReleaseFile $Image).Length -ne $Length){throw 'The disc length has changed.'}
Confirm-NuFile $Image $Digest
$GuestMiB=if($Light){3072}else{4096}
$Options=@('-L',$BiosDir,'-no-user-config','-name','nu_ OS 2.1 Linux')
if($Firmware -eq 'Secure'){
    $Options+=@('-machine','q35,smm=on','-accel','tcg,thread=multi,tb-size=128','-cpu','max',
               '-global','driver=cfi.pflash01,property=secure,value=on')
} else {
    $Options+=@('-machine','q35','-accel','whpx','-cpu','Nehalem-v1')
}
$Adapter=if($Internet){'user,model=virtio-net-pci'}else{'none'}
$Options+=@('-smp','3','-m',[string]$GuestMiB,'-no-reboot',
    '-display','gtk','-vga','none','-device','VGA,xres=1280,yres=800,vgamem_mb=32',
    '-device','qemu-xhci','-device','usb-tablet','-nic',$Adapter,'-monitor','none',
    '-serial','none','-rtc','base=utc')
$Audio=if($Mute){'none'}else{'dsound'}
$Options+=@('-audiodev',"$Audio,in.voices=0,id=player",'-device','ich9-intel-hda','-device','hda-output,audiodev=player')
if($Firmware -ne 'BIOS'){
    $Uefi=Join-Path $Kit 'firmware'
    if($Firmware -eq 'Secure'){
        $Code=Join-Path $Uefi 'OVMF_CODE_4M.secboot.fd'
        $BootVars=Join-Path $Uefi 'OVMF_VARS_4M.ms.fd'
    } else {
        $Code=Join-Path $Uefi 'OVMF_CODE_4M.fd'
        $BootVars=Join-Path $Uefi 'OVMF_VARS_4M.fd'
    }
    $Code=$Code.Replace('\','/')
    $BootVars=$BootVars.Replace('\','/')
    $Options+=@('-drive',"if=pflash,unit=0,format=raw,readonly=on,file=$Code",
              '-drive',"if=pflash,unit=1,format=raw,snapshot=on,file=$BootVars")
}
$DiscPath=$Image.Replace('\','/')
$Options+=@('-drive',"file=$DiscPath,format=raw,media=cdrom,if=ide,index=2,readonly=on,id=livecd",'-boot','order=d')
Write-Output "Verified $Disc for a $Firmware live session with $GuestMiB MiB of guest memory."
if($Internet){
    Write-Output 'Network selected. QEMU user networking is enabled without forwarded ports.'
} else { Write-Output 'Offline session. No guest network adapter.' }
if($Mute){Write-Output 'Silent playback.'}else{Write-Output 'Playback only. No microphone.'}
if($CheckOnly){return}
$System=Get-CimInstance -ClassName Win32_OperatingSystem
$MemoryFloor=$GuestMiB+2048
$VirtualFloor=$GuestMiB+[Math]::Max(4608.0,[Math]::Ceiling([double]$System.TotalVirtualMemorySize * 0.06 / 1024))
if([int64]$System.FreePhysicalMemory -lt $MemoryFloor*1024 -or [int64]$System.FreeVirtualMemory -lt $VirtualFloor*1024){
    throw "Close other heavy applications. This session needs $MemoryFloor MiB of free physical memory and $VirtualFloor MiB of available virtual memory. Use -Light to select a 3072 MiB guest."
}
Write-Output 'Starting the live desktop. This session has no shared folders or installation disk. Files created in it disappear on exit.'
Push-Location -LiteralPath (Split-Path -LiteralPath $Player)
try {
    & $Player @Options
    if($LASTEXITCODE -ne 0){throw 'The virtual machine stopped with an error. Check the space available and the selected firmware. Fast UEFI and BIOS modes need Windows Hypervisor Platform.'}
} finally { Pop-Location }
