; Установщик osu! Studio для Inno Setup 6 (https://jrsoftware.org/isinfo.php)
; Сборка: ISCC /DAppVersion=X.Y.Z installer\osu_studio.iss — обычно через build_release.bat

#ifndef AppVersion
  #define AppVersion "4.9.1"
#endif

[Setup]
AppId={{6F1C2A7E-4B0D-4C8E-9A51-0D3B7E2F9C11}
AppName=osu! Studio PRO
AppVersion={#AppVersion}
AppPublisher=osu Studio
AppPublisherURL=https://github.com/sk1pti/osu_studio
AppSupportURL=https://github.com/sk1pti/osu_studio/issues
AppUpdatesURL=https://github.com/sk1pti/osu_studio/releases
AppComments=Инструмент для мапперов osu!
VersionInfoVersion={#AppVersion}.0
VersionInfoCompany=osu Studio
VersionInfoDescription=osu! Studio PRO — установщик
VersionInfoProductName=osu! Studio PRO
UninstallDisplayName=osu! Studio PRO
SetupIconFile=..\studio_pro\ui\assets\app.ico
DefaultDirName={autopf}\osu Studio
DefaultGroupName=osu! Studio
OutputDir=..\dist\installer
OutputBaseFilename=osu_studio_setup_{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
UninstallDisplayIcon={app}\osu_studio.exe
; Программа хранит данные в %APPDATA%, поэтому при удалении они не трогаются
; (пользователь сам решает, удалять ли папку).

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "Создать значок на рабочем столе"; GroupDescription: "Дополнительно:"
Name: "assoc"; Description: "Пункт «Открыть в osu! Studio» в контекстном меню .osu и .osz"; GroupDescription: "Дополнительно:"

[Files]
Source: "..\dist\osu_studio\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\osu! Studio PRO"; Filename: "{app}\osu_studio.exe"
Name: "{group}\Удалить osu! Studio"; Filename: "{uninstallexe}"
Name: "{autodesktop}\osu! Studio PRO"; Filename: "{app}\osu_studio.exe"; Tasks: desktopicon

[Registry]
; Контекстное меню Проводника для .osu и .osz (без прав администратора, только для текущего пользователя)
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.osu\shell\OpenWithOsuStudio"; ValueType: string; ValueName: ""; ValueData: "Открыть в osu! Studio"; Tasks: assoc; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.osu\shell\OpenWithOsuStudio\command"; ValueType: string; ValueName: ""; ValueData: """{app}\osu_studio.exe"" ""%1"""; Tasks: assoc; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.osz\shell\OpenWithOsuStudio"; ValueType: string; ValueName: ""; ValueData: "Открыть в osu! Studio"; Tasks: assoc; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.osz\shell\OpenWithOsuStudio\command"; ValueType: string; ValueName: ""; ValueData: """{app}\osu_studio.exe"" ""%1"""; Tasks: assoc; Flags: uninsdeletekey

[Run]
Filename: "{app}\osu_studio.exe"; Description: "Запустить osu! Studio PRO"; Flags: nowait postinstall skipifsilent
