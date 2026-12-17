#define MyAppName "Folio"
#define MyAppVersion "1.4.7"
#define MyAppPublisher "Folio"
#define MyAppExeName "Folio.exe"

[Setup]
AppId={{8A1BD429-A84E-4FBB-8F59-B0E27A90324D}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\Folio
DefaultGroupName=Folio
DisableProgramGroupPage=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
#define MyDistDir GetEnv("FOLIO_DIST_DIR")
#define MySetupDir GetEnv("FOLIO_SETUP_DIR")
#define MyProjectDir GetEnv("FOLIO_PROJECT_DIR")
OutputDir={#MySetupDir}
OutputBaseFilename=Folio-Setup
SetupIconFile={#MyProjectDir}\assets\Folio.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
Uninstallable=yes
ChangesAssociations=no

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "Создать ярлык на рабочем столе"; GroupDescription: "Дополнительно:"; Flags: unchecked

[Files]
Source: "{#MyDistDir}\Folio\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#MyProjectDir}\redist\python-3.13.17-amd64.exe"; DestDir: "{tmp}"; DestName: "Folio-Python-Runtime.exe"
Source: "{#MyProjectDir}\redist\MicrosoftEdgeWebView2Setup.exe"; DestDir: "{tmp}"; DestName: "Folio-WebView2-Setup.exe"
Source: "{#MyProjectDir}\redist\vc_redist.x64.exe"; DestDir: "{tmp}"; DestName: "Folio-VC-Redist.exe"
Source: "{#MyProjectDir}\install_prerequisites.ps1"; DestDir: "{tmp}"; DestName: "Folio-Prerequisites.ps1"

[Icons]
Name: "{group}\Folio"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"
Name: "{autodesktop}\Folio"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon
Name: "{group}\Удалить Folio"; Filename: "{uninstallexe}"

[Run]
Filename: "powershell.exe"; Parameters: "-NoLogo -NoProfile -ExecutionPolicy Bypass -File ""{tmp}\Folio-Prerequisites.ps1"" -AppDir ""{app}"" -PythonInstaller ""{tmp}\Folio-Python-Runtime.exe"" -WebView2Installer ""{tmp}\Folio-WebView2-Setup.exe"" -VcRedistInstaller ""{tmp}\Folio-VC-Redist.exe"""; StatusMsg: "Проверяю и устанавливаю необходимые компоненты Folio…"; Flags: runhidden waituntilterminated
Filename: "{app}\{#MyAppExeName}"; Description: "Запустить Folio"; WorkingDir: "{app}"; Flags: postinstall nowait skipifsilent

[UninstallRun]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Folio LAN access"""; Flags: runhidden waituntilterminated

[UninstallDelete]
; User data is deliberately outside {app}; uninstall never removes books, progress, dictionaries or models.
Type: filesandordirs; Name: "{app}\_installer-cache"

[Code]
function InitializeSetup(): Boolean;
begin
  Result := IsWin64;
  if not Result then
    MsgBox('Эта сборка Folio предназначена для Windows 10/11 x64.', mbError, MB_OK);
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
  Ok: Boolean;
begin
  if CurStep = ssPostInstall then
  begin
    { Replace an older rule with the same display name, then allow only the
      directly connected local subnet on Folio's reserved LAN port range. }
    Exec(ExpandConstant('{sys}\netsh.exe'),
      'advfirewall firewall delete rule name="Folio LAN access"', '', SW_HIDE,
      ewWaitUntilTerminated, ResultCode);
    Ok := Exec(ExpandConstant('{sys}\netsh.exe'),
      'advfirewall firewall add rule name="Folio LAN access" dir=in action=allow protocol=TCP localport=30413-30418 remoteip=localsubnet profile=any',
      '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
    if (not Ok) or (ResultCode <> 0) then
      MsgBox('Не удалось автоматически добавить правило брандмауэра Windows. Folio продолжит работать на этом ПК, но телефон может не подключиться. Разреши входящие TCP-подключения для портов 30413–30418 из локальной подсети или повтори установку от администратора.', mbError, MB_OK);
  end;
end;
