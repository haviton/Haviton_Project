; Інсталятор станції Haviton (Inno Setup).
; Версію передає збірка: ISCC /DMyAppVersion=0109122026 haviton.iss

#ifndef MyAppVersion
  #define MyAppVersion "dev"
#endif
#ifndef MyBuild
  #define MyBuild "0"
#endif

[Setup]
AppId={{AAA8254C-83E1-4C25-BACB-EDF157F383BB}
AppName=Haviton
AppVersion={#MyAppVersion}
AppVerName=Haviton {#MyAppVersion} (збірка {#MyBuild})
VersionInfoVersion=1.0.{#MyBuild}.0
VersionInfoProductTextVersion={#MyAppVersion} (збірка {#MyBuild})
AppPublisher=haviton
DefaultDirName={autopf}\Haviton
DefaultGroupName=Haviton
OutputDir=..\Output
OutputBaseFilename=HavitonSetup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
; оформлення Haviton: панель «з кодом» і логотип (картинки малює tools\installer_art.py перед збіркою)
WizardImageFile=art\wizard_100.bmp,art\wizard_125.bmp,art\wizard_150.bmp,art\wizard_175.bmp,art\wizard_200.bmp
WizardSmallImageFile=art\small_100.bmp,art\small_125.bmp,art\small_150.bmp,art\small_175.bmp,art\small_200.bmp
WizardImageStretch=no
SetupIconFile=art\haviton.ico
InfoBeforeFile=art\whatsnew.txt
; менше кроків: без вибору мови, групи меню й окремої сторінки «Готово до встановлення»
ShowLanguageDialog=no
LanguageDetectionMethod=none
DisableProgramGroupPage=yes
DisableDirPage=auto
DisableReadyPage=yes
DisableWelcomePage=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\Haviton.exe
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "ukrainian"; MessagesFile: "compiler:Languages\Ukrainian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Messages]
ukrainian.WelcomeLabel1=Вітаємо в Haviton
ukrainian.WelcomeLabel2=Версія {#MyAppVersion}, збірка {#MyBuild}.%n%nHaviton — станція, де штучний інтелект разом із рушієм Godot будує 3D-ігри розділ за розділом: задум, дизайн, будівництво, перевірка й оцінка.%n%nВстановлення займе хвилину. Якщо Haviton відкритий — його буде закрито й відкрито знову.
ukrainian.InfoBeforeLabel=Що змінилося в цій версії:
ukrainian.InfoBeforeClickLabel=Натисніть «Далі», щоб встановити Haviton.
ukrainian.FinishedHeadingLabel=Haviton встановлено
ukrainian.FinishedLabel=Ярлик Haviton — на робочому столі й у меню «Пуск». Гарних ігор!

[Files]
Source: "..\dist\Haviton\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Haviton"; Filename: "{app}\Haviton.exe"
Name: "{group}\{cm:UninstallProgram,Haviton}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Haviton"; Filename: "{app}\Haviton.exe"

[Run]
Filename: "{app}\Haviton.exe"; Description: "{cm:LaunchProgram,Haviton}"; Flags: nowait postinstall skipifsilent
; автоматичне оновлення (тихе встановлення) — Haviton відкривається знову сам
Filename: "{app}\Haviton.exe"; Flags: nowait; Check: WizardSilent
