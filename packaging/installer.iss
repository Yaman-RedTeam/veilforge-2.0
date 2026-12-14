; Inno Setup 6 script. Built by packaging\build.ps1.
#define AppName "VEILFORGE 2.0"
#define AppVersion "2.1.0"
#define AppPublisher "YAMAN.REDTEAM"

[Setup]
AppId={{7B3F4C1E-5A2D-4E8B-9C41-2F6D8A0E1B57}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppCopyright=Copyright (c) 2026 YAMAN.REDTEAM
DefaultDirName={autopf}\VeilForge 2.0
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
LicenseFile=..\LICENSE
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputDir=..\release
OutputBaseFilename=VeilForge-{#AppVersion}-Setup-x64
SetupIconFile=..\build\veilforge.ico
UninstallDisplayIcon={app}\VeilForge.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
AppComments=Developed by YAMAN.REDTEAM

[Messages]
BeveledLabel=DEVELOPED BY YAMAN.REDTEAM

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\VeilForge\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\VeilForge.exe"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\VeilForge.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\VeilForge.exe"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
