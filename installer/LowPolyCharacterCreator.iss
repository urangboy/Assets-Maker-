; Inno Setup Script for LowPoly Character Creator (Windows 10/11 64-bit)
; Compile with Inno Setup 6 (https://jrsoftware.org/isinfo.php) on Windows.

#define MyAppName "LowPoly Character Creator"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "LowPoly Character Creator"
#define MyAppURL "https://github.com/urangboy/Assets-Maker-"

[Setup]
AppId={{8F9C32E1-6E31-4C5E-A28D-9C64E8A71D02}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
DefaultDirName={localappdata}\LowPolyCharacterCreator
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
OutputDir=..\dist
OutputBaseFilename=LowPolyCharacterCreator-Setup-v{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\*"; DestDir: "{app}"; Excludes: ".git\*;runtime\*;models\*;output\*;dist\*;build\*;__pycache__\*"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\start.bat"; WorkingDir: "{app}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{app}\uninstall.bat"; WorkingDir: "{app}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\start.bat"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\Install-and-Run.bat"; Description: "Install local AI runtime and launch {#MyAppName}"; Flags: postinstall nowait skipifsilent
