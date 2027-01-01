; Setup für den angemeldeten Benutzer, ohne Adminrechte. Aufruf über tools/build.py
#ifndef Version
  #error Bitte über tools/build.py bauen
#endif

[Setup]
AppId={{B0C9B7F6-3B1D-4E0A-9C55-6A1F6E0D2C64}
AppName=Mittig
AppVersion={#Version}
AppVerName=Mittig {#Version}
AppPublisher=Seven64
AppPublisherURL=https://github.com/Seven64/mittig
AppSupportURL=https://github.com/Seven64/mittig/issues
AppUpdatesURL=https://github.com/Seven64/mittig/releases
VersionInfoVersion={#Version}
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
DefaultDirName={autopf}\Mittig
DisableProgramGroupPage=yes
DisableDirPage=auto
DisableWelcomePage=no
OutputBaseFilename=Mittig-Setup-{#Version}
Compression=lzma2/max
SolidCompression=yes
#ifdef Signieren
SignTool=signieren
SignedUninstaller=yes
#endif
SetupIconFile=..\src\mittig\assets\app.ico
UninstallDisplayIcon={app}\Mittig.exe
UninstallDisplayName=Mittig
WizardStyle=modern
WizardImageFile=seite-100.bmp,seite-200.bmp
WizardSmallImageFile=ecke-100.bmp,ecke-200.bmp
ShowLanguageDialog=auto
; Nur Mittig selbst schließen, nicht den Browser oder Teams, die gerade die Kamera-DLL geladen haben
CloseApplications=yes
CloseApplicationsFilter=Mittig.exe
RestartApplications=no

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
de.Autostart=Mit Windows starten
en.Autostart=Start with Windows
de.Camera=Virtuelle Kamera wird eingerichtet …
en.Camera=Setting up the virtual camera …
de.CameraFailed=Die virtuelle Kamera ließ sich nicht einrichten. Mittig bietet das beim Start noch einmal an.
en.CameraFailed=The virtual camera could not be set up. Mittig will offer to do this again when it starts.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked
Name: "autostart"; Description: "{cm:Autostart}"; Flags: unchecked

[InstallDelete]
; Reste älterer Versionen. Eine noch geladene Kamera-DLL bleibt liegen und stört nicht.
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\kamera"

[Files]
Source: "{#App}\*"; DestDir: "{app}"; Excludes: "\kamera\*"; Flags: recursesubdirs ignoreversion
; Jede Version hat einen eigenen Ordner, deshalb blockiert eine geladene DLL kein Update.
Source: "{#App}\kamera\*"; DestDir: "{app}\kamera"; Flags: recursesubdirs ignoreversion onlyifdoesntexist uninsrestartdelete

[Icons]
Name: "{autoprograms}\Mittig"; Filename: "{app}\Mittig.exe"; AppUserModelID: "Seven64.Mittig"
Name: "{autodesktop}\Mittig"; Filename: "{app}\Mittig.exe"; AppUserModelID: "Seven64.Mittig"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Mittig"; ValueData: """{app}\Mittig.exe"" --minimiert"; Tasks: autostart
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "Mittig"; Flags: uninsdeletevalue

[Run]
Filename: "{app}\Mittig.exe"; Description: "{cm:LaunchProgram,Mittig}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\regsvr32.exe"; Parameters: "/s /u ""{app}\kamera\{#Version}\MittigCam64.dll"""; RunOnceId: "Kamera64"
Filename: "{syswow64}\regsvr32.exe"; Parameters: "/s /u ""{app}\kamera\{#Version}\MittigCam32.dll"""; RunOnceId: "Kamera32"

[UninstallDelete]
Type: filesandordirs; Name: "{localappdata}\Mittig\logs"
Type: dirifempty; Name: "{localappdata}\Mittig"
Type: filesandordirs; Name: "{app}\kamera"

[Code]
function Register(const Exe, Dll: String): Boolean;
var
  Code: Integer;
begin
  Result := Exec(Exe, '/s "' + ExpandConstant('{app}\kamera\{#Version}\') + Dll + '"', '', SW_HIDE, ewWaitUntilTerminated, Code) and (Code = 0);
  Log(Format('%s: %d', [Dll, Code]));
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Ok: Boolean;
begin
  if CurStep = ssPostInstall then
  begin
    WizardForm.StatusLabel.Caption := CustomMessage('Camera');
    Ok := Register(ExpandConstant('{sys}\regsvr32.exe'), 'MittigCam64.dll');
    Ok := Register(ExpandConstant('{syswow64}\regsvr32.exe'), 'MittigCam32.dll') and Ok;
    if not Ok then
      SuppressibleMsgBox(CustomMessage('CameraFailed'), mbInformation, MB_OK, IDOK);
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if (CurUninstallStep = usPostUninstall) and not UninstallSilent then
    if DirExists(ExpandConstant('{userappdata}\Mittig')) and
       (MsgBox('Auch die Einstellungen von Mittig löschen?' + #13#10 + 'Delete the settings of Mittig as well?', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES) then
      DelTree(ExpandConstant('{userappdata}\Mittig'), True, True, True);
end;
