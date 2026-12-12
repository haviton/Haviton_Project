; Інсталятор станції Haviton (Inno Setup).
; Версію передає збірка: ISCC /DMyAppVersion=0109122026 haviton.iss

#ifndef MyAppVersion
  #define MyAppVersion "dev"
#endif

[Setup]
AppId={{AAA8254C-83E1-4C25-BACB-EDF157F383BB}
AppName=Haviton
AppVersion={#MyAppVersion}
AppVerName=Haviton {#MyAppVersion}
AppPublisher=haviton
DefaultDirName={autopf}\Haviton
DefaultGroupName=Haviton
OutputDir=..\Output
OutputBaseFilename=HavitonSetup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\Haviton.exe
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "ukrainian"; MessagesFile: "compiler:Languages\Ukrainian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\Haviton\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Haviton"; Filename: "{app}\Haviton.exe"
Name: "{group}\{cm:UninstallProgram,Haviton}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Haviton"; Filename: "{app}\Haviton.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Haviton.exe"; Description: "{cm:LaunchProgram,Haviton}"; Flags: nowait postinstall skipifsilent
; автоматичне оновлення (тихе встановлення) — Haviton відкривається знову сам
Filename: "{app}\Haviton.exe"; Flags: nowait; Check: WizardSilent
