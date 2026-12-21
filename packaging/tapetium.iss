; iscc /DVersion=0.1.1 packaging\tapetium.iss   (after PyInstaller)
#ifndef Version
  #define Version "0.1.1"
#endif

[Setup]
AppId={{6F0B7C52-6E0D-4B0E-9C57-7A3E0D6C1A11}
AppName=Tapetium
AppVersion={#Version}
AppPublisher=Murat Emre Biçici
DefaultDirName={autopf}\Tapetium
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
LicenseFile=..\LICENSE
OutputDir=..\dist
OutputBaseFilename=Tapetium-{#Version}-setup
SetupIconFile=tapetium.ico
UninstallDisplayIcon={app}\Tapetium.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "tr"; MessagesFile: "compiler:Languages\Turkish.isl"

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\Tapetium\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Tapetium"; Filename: "{app}\Tapetium.exe"

[Run]
Filename: "{app}\Tapetium.exe"; Description: "{cm:LaunchProgram,Tapetium}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\Tapetium.exe"; Parameters: "--quit"; RunOnceId: "Quit"; Flags: skipifdoesntexist

[UninstallDelete]
; Settings and favourites stay, the copies of the pictures go
Type: filesandordirs; Name: "{localappdata}\ium\tapetium\cache"
Type: files; Name: "{localappdata}\ium\modules\tapetium.json"

[Code]
procedure CurUninstallStepChanged(Step: TUninstallStep);
begin
  if Step = usPostUninstall then
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Tapetium');
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  if FileExists(ExpandConstant('{app}\Tapetium.exe')) then
  begin
    Exec(ExpandConstant('{app}\Tapetium.exe'), '--quit', '', SW_HIDE, ewWaitUntilTerminated, Code);
    Sleep(1500);
  end;
  Result := '';
end;
