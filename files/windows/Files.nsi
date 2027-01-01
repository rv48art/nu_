!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "x64.nsh"
Unicode True
Name "nu_ Files"
OutFile "OUTPUT_EXE"
InstallDir "$LOCALAPPDATA\Programs\nu_ Files"
RequestExecutionLevel user
SetCompressor /FINAL zlib
SetDatablockOptimize on
ShowInstDetails nevershow
ShowUninstDetails nevershow
VIProductVersion "0.1.1.0"
VIAddVersionKey "ProductName" "nu_ Files"
VIAddVersionKey "CompanyName" "Haru Studio"
VIAddVersionKey "LegalCopyright" "Haru Studio"
VIAddVersionKey "FileDescription" "nu_ Files installer"
VIAddVersionKey "FileVersion" "0.1.1"
!define MUI_ICON "APP_ICON"
!define MUI_UNICON "APP_ICON"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "nu_ Files"
!define MUI_WELCOMEPAGE_TEXT "Open files, read documents and convert media on your computer.$\r$\n$\r$\nThis installs the offline reader and encoder for your Windows account. You can choose which shortcuts to add.$\r$\n$\r$\nYour existing files and default apps stay in place."
!define MUI_COMPONENTSPAGE_SMALLDESC
!define MUI_FINISHPAGE_TITLE "nu_ Files is ready"
!define MUI_FINISHPAGE_TEXT "Choose a file or drop it into nu_ Files. Save a nu_ copy, then use Export original to restore the original bytes."
!define MUI_FINISHPAGE_RUN "$INSTDIR\nu_ Files.exe"
!define MUI_FINISHPAGE_RUN_NOTCHECKED
!define MUI_FINISHPAGE_RUN_TEXT "Open nu_ Files"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

!define UNKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\Haru.nuFiles"
Function .onInit
  IfFileExists "$SYSDIR\kernel32.dll" +2
    Abort
  !ifdef NU_TEST
    StrCpy $INSTDIR "TEST_PATH"
  !else
    StrCpy $INSTDIR "$LOCALAPPDATA\Programs\nu_ Files"
  !endif
  ${IfNot} ${RunningX64}
    MessageBox MB_OK "nu_ Files needs 64-bit Windows." /SD IDOK
    Abort
  ${EndIf}
  SetShellVarContext current
  SetRegView 64
  IfFileExists "$INSTDIR\*.*" 0 ready
    MessageBox MB_OK|MB_ICONEXCLAMATION "This folder already contains files. Remove the older installation from Settings or move your files before trying again." /SD IDOK
    SetErrorLevel 2
    Abort
  ready:
FunctionEnd

!macro Associate Ext Name
  WriteRegStr HKCU "Software\Classes\Haru.nuFiles.${Ext}" "" "nu_ ${Name}"
  WriteRegStr HKCU "Software\Classes\Haru.nuFiles.${Ext}\DefaultIcon" "" '"$INSTDIR\nu_ Files.exe",0'
  WriteRegStr HKCU "Software\Classes\Haru.nuFiles.${Ext}\shell\open\command" "" '"$INSTDIR\nu_ Files.exe" "%1"'
  WriteRegStr HKCU "Software\Classes\.${Ext}\OpenWithProgids" "Haru.nuFiles.${Ext}" ""
  WriteRegStr HKCU "Software\Haru Studio\nu_ Files\Capabilities\FileAssociations" ".${Ext}" "Haru.nuFiles.${Ext}"
!macroend

Section "nu_ Files and offline converters" CORE
  SectionIn RO
  SetOutPath "$INSTDIR"
  SetOverwrite off
  !include "PAYLOAD_LIST"
  WriteUninstaller "$INSTDIR\Remove nu_ Files.exe"
  !ifndef NU_TEST
    WriteRegStr HKCU "${UNKEY}" "DisplayName" "nu_ Files"
    WriteRegStr HKCU "${UNKEY}" "UninstallString" '"$INSTDIR\Remove nu_ Files.exe"'
    WriteRegStr HKCU "${UNKEY}" "DisplayVersion" "0.1.1"
    WriteRegStr HKCU "${UNKEY}" "Publisher" "Haru Studio"
    WriteRegStr HKCU "${UNKEY}" "InstallLocation" "$INSTDIR"
    WriteRegStr HKCU "${UNKEY}" "DisplayIcon" "$INSTDIR\nu_ Files.exe"
    WriteRegDWORD HKCU "${UNKEY}" "NoModify" 1
    WriteRegDWORD HKCU "${UNKEY}" "NoRepair" 1
    WriteRegDWORD HKCU "${UNKEY}" "EstimatedSize" KIB_SIZE
  !endif
  ClearErrors
  ExecWait '"$INSTDIR\nu_ Files.exe" --check' $0
  IfErrors failed
  IntCmp $0 0 passed failed failed
  failed:
    MessageBox MB_OK|MB_ICONSTOP "The file check failed. Use Remove nu_ Files and install a fresh copy." /SD IDOK
    SetErrorLevel 4
    Abort
  passed:
SectionEnd
Section "Start menu shortcut" MENU
  !ifndef NU_TEST
    CreateShortcut "$SMPROGRAMS\nu_ Files.lnk" "$INSTDIR\nu_ Files.exe"
  !endif
SectionEnd
Section "List nu_ Files in Open with" TYPES
  !ifndef NU_TEST
    WriteRegStr HKCU "Software\Haru Studio\nu_ Files\Capabilities" "ApplicationName" "nu_ Files"
    WriteRegStr HKCU "Software\Haru Studio\nu_ Files\Capabilities" "ApplicationDescription" "Read local files and convert nu_ media."
    WriteRegStr HKCU "Software\RegisteredApplications" "Haru.nuFiles" "Software\Haru Studio\nu_ Files\Capabilities"
    !insertmacro Associate "nuimg" "Picture"
    !insertmacro Associate "nuaud" "Audio"
    !insertmacro Associate "nuvid" "Video"
    !insertmacro Associate "nuapp" "Program"
    !insertmacro Associate "nufile" "Document"
    WriteRegStr HKCU "Software\Classes\Applications\nu_ Files.exe\shell\open\command" "" '"$INSTDIR\nu_ Files.exe" "%1"'
    System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
  !endif
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${CORE} "Install the local reader, nu_ Mono and the media tools. No cloud account is required."
  !insertmacro MUI_DESCRIPTION_TEXT ${MENU} "Add a shortcut for the current Windows user."
  !insertmacro MUI_DESCRIPTION_TEXT ${TYPES} "Offer nu_ Files for the five nu_ file extensions. Your current defaults are preserved."
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Function un.onInit
  SetShellVarContext current
  SetRegView 64
  !ifdef NU_TEST
    StrCmp $INSTDIR "TEST_PATH" +2
    Abort
  !else
    StrCmp $INSTDIR "$LOCALAPPDATA\Programs\nu_ Files" +2
    Abort
  !endif
  IfFileExists "$INSTDIR\nu_ Files.exe" +2
    Abort
FunctionEnd

!macro Forget Ext
  DeleteRegValue HKCU "Software\Classes\.${Ext}\OpenWithProgids" "Haru.nuFiles.${Ext}"
  DeleteRegKey /ifempty HKCU "Software\Classes\.${Ext}\OpenWithProgids"
  DeleteRegKey /ifempty HKCU "Software\Classes\.${Ext}"
  DeleteRegKey HKCU "Software\Classes\Haru.nuFiles.${Ext}"
!macroend

Section "Uninstall"
  !ifndef NU_TEST
    Delete "$SMPROGRAMS\nu_ Files.lnk"
    !insertmacro Forget "nuimg"
    !insertmacro Forget "nuaud"
    !insertmacro Forget "nuvid"
    !insertmacro Forget "nuapp"
    !insertmacro Forget "nufile"
    DeleteRegKey HKCU "Software\Classes\Applications\nu_ Files.exe"
    DeleteRegValue HKCU "Software\RegisteredApplications" "Haru.nuFiles"
    DeleteRegKey HKCU "Software\Haru Studio\nu_ Files\Capabilities"
    DeleteRegKey /ifempty HKCU "Software\Haru Studio\nu_ Files"
    DeleteRegKey /ifempty HKCU "Software\Haru Studio"
    DeleteRegKey HKCU "${UNKEY}"
    System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
  !endif
  !include "REMOVAL_LIST"
  Delete "$INSTDIR\Remove nu_ Files.exe"
  RMDir "$INSTDIR"
SectionEnd
