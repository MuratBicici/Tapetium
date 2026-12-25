; iscc /DVersion=0.2.4 packaging\tapetium.iss   (after PyInstaller)
#ifndef Version
  #define Version "0.2.4"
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
; Known to the other ium programs from now on, also when it is never started on its own (Corium runs it inside itself)
Filename: "{app}\Tapetium.exe"; Parameters: "--register"; Flags: runhidden waituntilterminated
Filename: "{app}\Tapetium.exe"; Description: "{cm:LaunchProgram,Tapetium}"; Flags: nowait postinstall skipifsilent
; A silent update: what was running runs again
Filename: "{app}\Tapetium.exe"; Parameters: "--wait"; Flags: nowait; Check: WasRunning

[UninstallDelete]
; Settings and favourites stay, the copies of the pictures go
Type: filesandordirs; Name: "{localappdata}\ium\tapetium\cache"
Type: filesandordirs; Name: "{app}\_internal"

[Code]
var
  Running: Boolean;

procedure Quit();  // and wait until Windows lets the program's file go: what still runs cannot be replaced or deleted
var
  Code, Tries: Integer;
  Taken: TFileStream;
begin
  if not FileExists(ExpandConstant('{app}\Tapetium.exe')) then
    Exit;
  Exec(ExpandConstant('{app}\Tapetium.exe'), '--quit', '', SW_HIDE, ewWaitUntilTerminated, Code);
  for Tries := 1 to 80 do
  begin
    Sleep(250);
    try
      Taken := TFileStream.Create(ExpandConstant('{app}\Tapetium.exe'), fmOpenReadWrite);
      Taken.Free;
      Exit;
    except
    end;
  end;
end;

function WasRunning(): Boolean;
begin
  if Running then
  begin
    Sleep(2000);  // Corium, if it ran the module, takes it back when it is registered; then no copy of its own is started
    if FileExists(ExpandConstant('{localappdata}\ium\tapetium\running.lock')) then
      Running := False;
  end;
  Result := Running;
end;

procedure RemoveTask();  // the one that starts it with the sign-in (iumkit's autostart.py). Only ours: other users have tasks of their own
var
  Service, Folder, Tasks, Task: Variant;
  Name, Path: String;
  Index: Integer;
begin
  try
    Service := CreateOleObject('Schedule.Service');
    Service.Connect();
    Folder := Service.GetFolder('\');
    Tasks := Folder.GetTasks(0);
    for Index := Tasks.Count downto 1 do
    begin
      Task := Tasks.Item(Index);
      Name := Task.Name;
      if Pos('Tapetium-S-1-', Name) = 1 then
      begin
        Path := Task.Definition.Actions.Item(1).Path;
        if CompareText(Path, ExpandConstant('{app}\Tapetium.exe')) = 0 then
          Folder.DeleteTask(Name, 0);
      end;
    end;
  except
    Log('The sign-in task was not removed: ' + GetExceptionMessage);
  end;
end;

procedure CurUninstallStepChanged(Step: TUninstallStep);
var
  Packs: String;
begin
  if Step = usUninstall then
    Quit();
  if Step = usPostUninstall then
  begin
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Tapetium');
    RemoveTask();
    Packs := ExpandConstant('{localappdata}\ium\packs\tapetium');
    if not FileExists(Packs + '\host.txt') then  // with it the module belongs to Corium, which goes on running it
    begin
      DelTree(Packs, True, True, True);
      DeleteFile(ExpandConstant('{localappdata}\ium\modules\tapetium.json'));
    end;
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Running := WizardSilent and FileExists(ExpandConstant('{app}\Tapetium.exe')) and FileExists(ExpandConstant('{localappdata}\ium\tapetium\running.lock'));
  Quit();
  Result := '';
end;
