[Setup]
AppName=MarkItDown Converter
AppVersion=1.0
DefaultDirName={autopf}\MarkItDownConverter
DefaultGroupName=MarkItDown Converter
OutputDir=.\InstallerOutput
OutputBaseFilename=MarkItDown_Setup
Compression=lzma
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64

[Files]
; Pulls your freshly compiled standalone app from the dist folder
Source: "dist\Mark_it_down.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
; Automatically creates a clean shortcut on the user's desktop
Name: "{autodesktop}\MarkItDown Converter"; Filename: "{app}\Mark_it_down.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"

[Run]
; Launches the converter smoothly at the end of the installer
Filename: "{app}\Mark_it_down.exe"; Description: "Launch MarkItDown Converter"; Flags: nowait postinstall skipifsilent