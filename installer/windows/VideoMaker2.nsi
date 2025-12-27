; VideoMaker2 NSIS Installer (template)
; Build the PyInstaller executable first (dist/VideoMaker2.exe), then run:
;   makensis installer\windows\VideoMaker2.nsi

!define APP_NAME "VideoMaker2"
!define APP_EXE "VideoMaker2.exe"

OutFile "${APP_NAME}-Setup.exe"
InstallDir "$PROGRAMFILES\${APP_NAME}"
RequestExecutionLevel admin

Page directory
Page instfiles

Section "Install"
  SetOutPath "$INSTDIR"

  ; Update this path to match your build output.
  File /oname=${APP_EXE} "dist\${APP_EXE}"

  CreateShortCut "$DESKTOP\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}"
  CreateShortCut "$SMPROGRAMS\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}"
SectionEnd

Section "Uninstall"
  Delete "$DESKTOP\${APP_NAME}.lnk"
  Delete "$SMPROGRAMS\${APP_NAME}.lnk"
  Delete "$INSTDIR\${APP_EXE}"
  RMDir "$INSTDIR"
SectionEnd
