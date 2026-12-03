; Inno Setup script for Quanttum Downloader.   Build:  iscc /DAppVersion=0.4.0 installer\QuanttumDownloader.iss
; Run it after `pyinstaller --noconfirm QuanttumDownloader.spec` (needs dist\QuanttumDownloader\).
#ifndef AppVersion
  #define AppVersion "0.4.0"
#endif
#define AppName "Quanttum Downloader"
#define AppExe "QuanttumDownloader.exe"

[Setup]
AppId={{B2F7E5C4-6A1D-4E8B-9C3A-5D7E1F2A4B60}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Quanttum
AppPublisherURL=https://github.com/Jquanttum/QuanttumDownloader
AppSupportURL=https://github.com/Jquanttum/QuanttumDownloader/issues
AppUpdatesURL=https://github.com/Jquanttum/QuanttumDownloader/releases
VersionInfoVersion={#AppVersion}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
LicenseFile=..\LICENSE
OutputDir=..\dist
OutputBaseFilename=QuanttumDownloader-Setup-{#AppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
WizardStyle=modern
WizardImageFile=wizard.bmp
WizardSmallImageFile=wizard_small.bmp
Compression=lzma2/max
SolidCompression=yes
; installs just for you (no administrator prompt); the user can choose "for all users" in the first dialog
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"; Flags: unchecked

[Files]
Source: "..\dist\QuanttumDownloader\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\THIRD_PARTY_NOTICES.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Start {#AppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; your downloads and your history/settings (in %APPDATA%) are never removed by uninstalling
Type: filesandordirs; Name: "{app}"
