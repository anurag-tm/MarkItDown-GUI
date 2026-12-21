; Build after creating the PyInstaller onedir distribution.
[Setup]
AppName=MarkItDown Offline
AppVersion=0.1.0
DefaultDirName={autopf}\MarkItDownOffline
DefaultGroupName=MarkItDown Offline
OutputDir=InstallerOutput
OutputBaseFilename=MarkItDownOffline_Setup
Compression=lzma
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64

[Files]
Source: "dist\MarkItDownOffline\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"

[Icons]
Name: "{autodesktop}\MarkItDown Offline"; Filename: "{app}\MarkItDownOffline.exe"; Tasks: desktopicon
Name: "{group}\MarkItDown Offline"; Filename: "{app}\MarkItDownOffline.exe"

[Run]
Filename: "{app}\MarkItDownOffline.exe"; Description: "Launch MarkItDown Offline"; Flags: nowait postinstall skipifsilent
