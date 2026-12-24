; Inno Setup script for the Windows installer (built by CI: iscc /DAppVersion=x.y.z installer\fae.iss).
; Installs per user (no admin), so the launcher can update itself in place.
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6C1E3F2A-9B7D-4F2E-A1C4-FAE000000001}
AppName=Furious Auto Exporter
AppVersion={#AppVersion}
AppPublisher=furiousgs3
AppPublisherURL=https://github.com/furiousgs3/furious-auto-exporter
DefaultDirName={localappdata}\Programs\Furious Auto Exporter
DefaultGroupName=Furious Auto Exporter
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=FuriousAutoExporter-Setup
SetupIconFile=..\assets\logo\fae.ico
UninstallDisplayIcon={app}\FuriousAutoExporter.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\dist\FuriousAutoExporter\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Furious Auto Exporter"; Filename: "{app}\FuriousAutoExporter.exe"
Name: "{userdesktop}\Furious Auto Exporter"; Filename: "{app}\FuriousAutoExporter.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\FuriousAutoExporter.exe"; Description: "Start Furious Auto Exporter"; Flags: nowait postinstall skipifsilent
