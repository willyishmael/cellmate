# Builds the Windows installer: dist\installer\Cellmate-Setup-<version>.exe
#
# Run from any folder, in the project's virtual environment, on Windows with Inno Setup 6 installed:
#   .\installer\build_windows.ps1

$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot)

$version = python -c "from model.version import get_version; print(get_version())"
if ($LASTEXITCODE) { exit $LASTEXITCODE }
Write-Host "Building Cellmate $version"

pyinstaller `
  --noconfirm `
  --windowed `
  --name Cellmate `
  --icon=data\icon.ico `
  --add-data "data\icon.ico;data" `
  --add-data "data\templates.json;data" `
  --add-data "data\arrow_light.svg;data" `
  --add-data "data\arrow_dark.svg;data" `
  --hidden-import=PySide6.QtCore `
  --hidden-import=PySide6.QtGui `
  --hidden-import=PySide6.QtWidgets `
  --hidden-import=openpyxl `
  --exclude-module=matplotlib `
  --exclude-module=PIL `
  --exclude-module=numpy `
  --exclude-module=pandas `
  --exclude-module=scipy `
  --exclude-module=tkinter `
  main.py
if ($LASTEXITCODE) { exit $LASTEXITCODE }

$iscc = (Get-Command iscc -ErrorAction SilentlyContinue).Source
if (-not $iscc) { $iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" }
& $iscc "/DMyAppVersion=$version" installer\cellmate.iss
if ($LASTEXITCODE) { exit $LASTEXITCODE }

Write-Host "Done: dist\installer\Cellmate-Setup-$version.exe"
