; Inno Setup 6 telepítő – a build_windows.bat hívja meg
#define AppName "Jelszószéf"
#define AppVersion "1.7.0"
#define AppExe "Jelszoszef.exe"

[Setup]
AppId={{6B0F5A7E-3C1D-4B8E-9E2A-5D7C1A9F4B21}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=CSRG
DefaultDirName={autopf}\Jelszoszef
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputBaseFilename=Jelszoszef-Setup
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
#if FileExists(CompilerPath + "Languages\Hungarian.isl")
Name: "hungarian"; MessagesFile: "compiler:Languages\Hungarian.isl"
#else
Name: "english"; MessagesFile: "compiler:Default.isl"
#endif

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\Jelszoszef\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
