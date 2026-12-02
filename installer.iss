#define AppName "XlVROX"
#define AppVersion "2.0.0"
[Setup]
AppId={{B7C1D6A2-5E0F-4D0B-9A55-58A1C0F0A1C1}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=XlVROX
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
OutputDir=installer
OutputBaseFilename=XlVROX_Setup_v{#AppVersion}
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"
[Files]
Source: "dist\XlVROX\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\XlVROX.exe"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\XlVROX.exe"; Tasks: desktopicon
[Run]
Filename: "{app}\XlVROX.exe"; Description: "Launch {#AppName}"; Flags: nowait postinstall skipifsilent
