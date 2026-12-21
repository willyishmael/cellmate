; Inno Setup script for the Windows installer: Cellmate-Setup-<version>.exe
;
; Built by installer\build_windows.ps1 after PyInstaller has made dist\Cellmate.
; The version comes from model/version.py: ISCC /DMyAppVersion=2.10.0 installer\cellmate.iss

#ifndef MyAppVersion
  #error Pass the version: ISCC /DMyAppVersion=x.y.z installer\cellmate.iss
#endif

[Setup]
; Never change the AppId: the installer uses it to find and replace an installed Cellmate.
AppId={{4E51F7D2-2DDB-43A4-AD22-5D63B7D05A14}
AppName=Cellmate
AppVersion={#MyAppVersion}
AppVerName=Cellmate {#MyAppVersion}
AppPublisher=William Tangka
VersionInfoVersion={#MyAppVersion}
; For the current user only, so no admin rights are needed: %LOCALAPPDATA%\Programs\Cellmate
PrivilegesRequired=lowest
DefaultDirName={autopf}\Cellmate
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist\installer
OutputBaseFilename=Cellmate-Setup-{#MyAppVersion}
SetupIconFile=..\data\icon.ico
UninstallDisplayIcon={app}\Cellmate.exe
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
; Close a running Cellmate before replacing it
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[InstallDelete]
; Remove the previous version's libraries, so none are left over after an update
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\Cellmate\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Cellmate"; Filename: "{app}\Cellmate.exe"
Name: "{autodesktop}\Cellmate"; Filename: "{app}\Cellmate.exe"; Tasks: desktopicon

[Run]
; Offered at the end of the wizard. Also runs after a silent install, so an update reopens Cellmate.
Filename: "{app}\Cellmate.exe"; Description: "{cm:LaunchProgram,Cellmate}"; Flags: nowait postinstall

; Templates and settings are in %APPDATA%\Cellmate, outside {app}: installing, updating
; and uninstalling never touch them.
