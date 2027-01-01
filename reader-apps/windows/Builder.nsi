!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "x64.nsh"
Unicode True
Name "nu_ File Apps"
OutFile "OUTPUT_EXE"
InstallDir "$LOCALAPPDATA\Programs\nu_ File Apps"
RequestExecutionLevel user
SetCompressor /FINAL zlib
SetDatablockOptimize on
ShowInstDetails nevershow
ShowUninstDetails nevershow
VIProductVersion "0.1.0.0"
VIAddVersionKey "ProductName" "nu_ File Apps"
VIAddVersionKey "CompanyName" "Haru Studio"
VIAddVersionKey "LegalCopyright" "Haru Studio"
VIAddVersionKey "FileDescription" "nu_ File Apps installer"
VIAddVersionKey "FileVersion" "0.1.0"
!define MUI_ICON "APP_ICON"
!define MUI_UNICON "APP_ICON"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "nu_ File Apps"
!define MUI_WELCOMEPAGE_TEXT "Build a Windows or Android reader from a nu_ program.$\r$\n$\r$\nThe kit includes a Windows template and three editable examples. Android export also needs JDK 17 and Android SDK 35.$\r$\n$\r$\nThis installs for your account and leaves your file associations alone."
!define MUI_COMPONENTSPAGE_SMALLDESC
!define MUI_FINISHPAGE_TITLE "nu_ File Apps is ready"
!define MUI_FINISHPAGE_TEXT "Choose Count.nu and Try a file, then open Colours.txt or Colours.nufile."
!define MUI_FINISHPAGE_RUN "$INSTDIR\nu_ File Apps.exe"
!define MUI_FINISHPAGE_RUN_NOTCHECKED
!define MUI_FINISHPAGE_RUN_TEXT "Open nu_ File Apps"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

!define UNKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\Haru.nuFileApps"
Function .onInit
  IfFileExists "$SYSDIR\kernel32.dll" +2
    Abort
  !ifdef NU_TEST
    StrCpy $INSTDIR "TEST_PATH"
  !else
    StrCpy $INSTDIR "$LOCALAPPDATA\Programs\nu_ File Apps"
  !endif
  ${IfNot} ${RunningX64}
    MessageBox MB_OK "nu_ File Apps needs 64-bit Windows." /SD IDOK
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

Section "nu_ File Apps and examples" CORE
  SectionIn RO
  SetOutPath "$INSTDIR"
  SetOverwrite off
  !include "PAYLOAD_LIST"
  WriteUninstaller "$INSTDIR\Remove nu_ File Apps.exe"
  !ifndef NU_TEST
    WriteRegStr HKCU "${UNKEY}" "DisplayName" "nu_ File Apps"
    WriteRegStr HKCU "${UNKEY}" "UninstallString" '"$INSTDIR\Remove nu_ File Apps.exe"'
    WriteRegStr HKCU "${UNKEY}" "DisplayVersion" "0.1.0"
    WriteRegStr HKCU "${UNKEY}" "Publisher" "Haru Studio"
    WriteRegStr HKCU "${UNKEY}" "InstallLocation" "$INSTDIR"
    WriteRegStr HKCU "${UNKEY}" "DisplayIcon" "$INSTDIR\nu_ File Apps.exe"
    WriteRegDWORD HKCU "${UNKEY}" "NoModify" 1
    WriteRegDWORD HKCU "${UNKEY}" "NoRepair" 1
    WriteRegDWORD HKCU "${UNKEY}" "EstimatedSize" KIB_SIZE
  !endif
  ClearErrors
  ExecWait '"$INSTDIR\nu_ File Apps.exe" --check' $0
  IfErrors failed
  IntCmp $0 0 passed failed failed
  failed:
    MessageBox MB_OK|MB_ICONSTOP "The file check failed. Use Remove nu_ File Apps and install a fresh copy." /SD IDOK
    SetErrorLevel 4
    Abort
  passed:
SectionEnd
Section "Start menu shortcut" MENU
  !ifndef NU_TEST
    CreateShortcut "$SMPROGRAMS\nu_ File Apps.lnk" "$INSTDIR\nu_ File Apps.exe"
  !endif
SectionEnd
!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${CORE} "Install the builder, examples and nu_ Mono. No cloud account required."
  !insertmacro MUI_DESCRIPTION_TEXT ${MENU} "Add a shortcut for the current Windows user."
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Function un.onInit
  SetShellVarContext current
  SetRegView 64
  !ifdef NU_TEST
    StrCmp $INSTDIR "TEST_PATH" +2
    Abort
  !else
    StrCmp $INSTDIR "$LOCALAPPDATA\Programs\nu_ File Apps" +2
    Abort
  !endif
  IfFileExists "$INSTDIR\nu_ File Apps.exe" +2
    Abort
FunctionEnd

Section "Uninstall"
  !ifndef NU_TEST
    Delete "$SMPROGRAMS\nu_ File Apps.lnk"
    DeleteRegKey HKCU "${UNKEY}"
  !endif
  !include "REMOVAL_LIST"
  Delete "$INSTDIR\Remove nu_ File Apps.exe"
  RMDir "$INSTDIR"
SectionEnd
