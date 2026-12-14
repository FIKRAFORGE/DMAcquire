; =====================================================================
; DMAcquire - Professional Windows Installer Script
; Application: DMAcquire (Unfiltered Serial Data Acquisition)
; Publisher:   FIKRAFORGE (https://www.fikraforge.com)
; Design:      Modern Liquid / Windows 11 Dynamic Fluent Theme
; Target:      Windows 10 / Windows 11 (x64)
; =====================================================================

#define MyAppName "DMAcquire"
#define MyAppVersion "1.0.1"
#define MyAppPublisher "FIKRAFORGE"
#define MyAppURL "https://fikraforge.com/portfolio/dmacquire"
#define MyAppSupportURL "https://fikraforge.com/contact"
#define MyAppExeName "DMAcquire.exe"
#define MyAppAssocName "DMAcquire Experiment Data"
#define MyAppAssocExt ".dma"
#define MyAppAssocKey "DMAcquire.DataFile"
#define MyAppCopyright "Copyright (C) 2026 FIKRAFORGE. All rights reserved."
#define MyAppGuid "{836B11E8-7ED7-4635-850C-6EAC6CA01C6D}"

#define InstallerDir SourcePath
#define AssetsDir InstallerDir + "assets"
#define ProjectDir InstallerDir + ".."
#define DistDir ProjectDir + "\dist"

[Setup]
; Unique application GUID (kept consistent for seamless upgrades)
AppId={{836B11E8-7ED7-4635-850C-6EAC6CA01C6D}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppSupportURL}
AppUpdatesURL={#MyAppURL}
AppCopyright={#MyAppCopyright}

; Executable Version Metadata (eliminates 0.0.0.0 in Windows File Properties)
VersionInfoVersion={#MyAppVersion}.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription={#MyAppName} Windows Setup Installer
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppVersion}
VersionInfoCopyright={#MyAppCopyright}

; Prevent overlapping Setup instances & detect running app cleanly
SetupMutex=DMAcquireSetupMutex,Global\DMAcquireSetupMutex

; Installation directories (consistent single per-user location, remembers previous dir on upgrade)
DefaultDirName={autopf}\FIKRAFORGE\{#MyAppName}
DefaultGroupName={#MyAppName}
UsePreviousAppDir=yes
UsePreviousTasks=yes
UsePreviousPrivileges=yes
DisableDirPage=auto
DisableProgramGroupPage=yes

; Architecture: 64-bit native on x64 and ARM64 emulation
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

; Privilege settings: clean per-user install by default (no confusing dual-scope HKCU/HKLM duplicates)
; IT admins can still pass /ALLUSERS on the command line when deploying machine-wide
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=commandline

; Output configuration
OutputDir={#DistDir}
OutputBaseFilename=DMAcquire-{#MyAppVersion}-Setup
SetupIconFile={#AssetsDir}\app_icon.ico
UninstallDisplayName={#MyAppName}
UninstallDisplayIcon={app}\{#MyAppExeName}

; Compression settings (LZMA2 Ultra)
Compression=lzma2/ultra64
SolidCompression=yes
LZMAUseSeparateProcess=yes
LZMANumBlockThreads=4

; Modern UI and Visuals
WizardStyle=modern dynamic windows11 hidebevels
WizardSizePercent=120,120

; Liquid style branding graphics (multi-DPI and dynamic dark mode support)
WizardImageFile={#AssetsDir}\wizard_large.bmp,{#AssetsDir}\wizard_large_150.bmp,{#AssetsDir}\wizard_large_200.bmp
WizardSmallImageFile={#AssetsDir}\wizard_small.bmp,{#AssetsDir}\wizard_small_150.bmp,{#AssetsDir}\wizard_small_200.bmp
WizardImageFileDynamicDark={#AssetsDir}\wizard_large_dark.bmp,{#AssetsDir}\wizard_large_dark_150.bmp,{#AssetsDir}\wizard_large_dark_200.bmp
WizardSmallImageFileDynamicDark={#AssetsDir}\wizard_small_dark.bmp,{#AssetsDir}\wizard_small_dark_150.bmp,{#AssetsDir}\wizard_small_dark_200.bmp

; Application lifecycle & file associations
CloseApplications=yes
CloseApplicationsFilter=*.exe
RestartApplications=no
ChangesAssociations=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
; Checked by default so users launch DMAcquire from the Desktop instead of re-running Setup
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
; Main application executable
Source: "{#DistDir}\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
; Application assets required at runtime for reports and dialogs
Source: "{#ProjectDir}\LOGO ICON.png"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#ProjectDir}\app_icon.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#AssetsDir}\app_icon.ico"; DestDir: "{app}\assets"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#MyAppExeName}"; Comment: "Unfiltered Serial Data Acquisition for Windows"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon; IconFilename: "{app}\{#MyAppExeName}"; Comment: "Unfiltered Serial Data Acquisition for Windows"

[Registry]
; Register App Paths so Windows Search and Win+R always locate DMAcquire cleanly
Root: HKA; Subkey: "Software\Microsoft\Windows\CurrentVersion\App Paths\{#MyAppExeName}"; ValueType: string; ValueName: ""; ValueData: "{app}\{#MyAppExeName}"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Microsoft\Windows\CurrentVersion\App Paths\{#MyAppExeName}"; ValueType: string; ValueName: "Path"; ValueData: "{app}"

; Register .dma file association
Root: HKA; Subkey: "Software\Classes\{#MyAppAssocExt}"; ValueType: string; ValueName: ""; ValueData: "{#MyAppAssocKey}"; Flags: uninsdeletevalue
Root: HKA; Subkey: "Software\Classes\{#MyAppAssocExt}\OpenWithProgids"; ValueType: string; ValueName: "{#MyAppAssocKey}"; ValueData: ""; Flags: uninsdeletevalue
Root: HKA; Subkey: "Software\Classes\{#MyAppAssocKey}"; ValueType: string; ValueName: ""; ValueData: "{#MyAppAssocName}"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\{#MyAppAssocKey}\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\{#MyAppExeName},0"
Root: HKA; Subkey: "Software\Classes\{#MyAppAssocKey}\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" ""%1"""

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent

[Code]
const
  UninstallSubKey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{#MyAppGuid}_is1';

type
  TInstallRecord = record
    Found: Boolean;
    RootKey: Integer;
    Version: string;
    InstallDir: string;
    ExePath: string;
    UninstallString: string;
  end;

// Helper function to check if DMAcquire is currently running
function IsAppRunning(const FileName: string): Boolean;
var
  FSWbemLocator: Variant;
  FWMIService: Variant;
  FWbemObjectSet: Variant;
begin
  Result := False;
  try
    FSWbemLocator := CreateOleObject('WbemScripting.SWbemLocator');
    FWMIService := FSWbemLocator.ConnectServer('', 'root\CIMV2', '', '');
    FWbemObjectSet := FWMIService.ExecQuery(
      Format('SELECT Name FROM Win32_Process WHERE Name = "%s"', [FileName])
    );
    Result := (FWbemObjectSet.Count > 0);
  except
    Result := False;
  end;
end;

// Read an existing installation record from a specific registry hive
function ReadInstallFromHive(RootKey: Integer): TInstallRecord;
var
  DirVal: string;
begin
  Result.Found := False;
  Result.RootKey := RootKey;
  Result.Version := '';
  Result.InstallDir := '';
  Result.ExePath := '';
  Result.UninstallString := '';

  if not RegKeyExists(RootKey, UninstallSubKey) then
    Exit;

  RegQueryStringValue(RootKey, UninstallSubKey, 'DisplayVersion', Result.Version);

  if not RegQueryStringValue(RootKey, UninstallSubKey, 'InstallLocation', DirVal) then
    RegQueryStringValue(RootKey, UninstallSubKey, 'Inno Setup: App Path', DirVal);

  Result.InstallDir := RemoveBackslashUnlessRoot(Trim(DirVal));

  if not RegQueryStringValue(RootKey, UninstallSubKey, 'UninstallString', Result.UninstallString) then
    Result.UninstallString := '';

  if Result.InstallDir <> '' then
    Result.ExePath := AddBackslash(Result.InstallDir) + '{#MyAppExeName}';

  // Consider it an active installation only if the executable or uninstaller actually exists
  if ((Result.ExePath <> '') and FileExists(Result.ExePath)) or
     ((Result.UninstallString <> '') and FileExists(RemoveQuotes(Result.UninstallString))) then
  begin
    Result.Found := True;
  end;
end;

// Compare dotted semantic versions (e.g. '1.0' vs '1.0.1'): returns -1, 0, or 1
function CompareVersions(const V1, V2: string): Integer;
var
  P1, P2, N1, N2: Integer;
  S1, S2, T1, T2: string;
begin
  S1 := Trim(V1);
  S2 := Trim(V2);
  Result := 0;

  while (S1 <> '') or (S2 <> '') do
  begin
    P1 := Pos('.', S1);
    if P1 > 0 then
    begin
      T1 := Copy(S1, 1, P1 - 1);
      Delete(S1, 1, P1);
    end
    else
    begin
      T1 := S1;
      S1 := '';
    end;

    P2 := Pos('.', S2);
    if P2 > 0 then
    begin
      T2 := Copy(S2, 1, P2 - 1);
      Delete(S2, 1, P2);
    end
    else
    begin
      T2 := S2;
      S2 := '';
    end;

    N1 := StrToIntDef(T1, 0);
    N2 := StrToIntDef(T2, 0);

    if N1 < N2 then
    begin
      Result := -1;
      Exit;
    end
    else if N1 > N2 then
    begin
      Result := 1;
      Exit;
    end;
  end;
end;

// Find the primary existing installation across HKCU and HKLM
function FindExistingInstall(): TInstallRecord;
var
  UserRec, MachineRec: TInstallRecord;
begin
  UserRec := ReadInstallFromHive(HKCU);
  MachineRec := ReadInstallFromHive(HKLM);

  if UserRec.Found and MachineRec.Found then
  begin
    // Prefer the newer version if both hives exist (from legacy dual-scope installs)
    if CompareVersions(UserRec.Version, MachineRec.Version) >= 0 then
      Result := UserRec
    else
      Result := MachineRec;
  end
  else if UserRec.Found then
    Result := UserRec
  else
    Result := MachineRec;
end;

// Silently run an existing uninstaller to remove legacy/duplicate installs cleanly
procedure CleanLegacyInstall(const Rec: TInstallRecord);
var
  UninsExe: string;
  ResultCode: Integer;
begin
  if not Rec.Found then Exit;
  UninsExe := RemoveQuotes(Trim(Rec.UninstallString));
  if (UninsExe <> '') and FileExists(UninsExe) then
  begin
    if (Rec.RootKey = HKLM) and (not IsAdminInstallMode) then
    begin
      // Request elevation only if removing an older HKLM machine-wide legacy copy
      ShellExec('runas', UninsExe, '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP-', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
    end
    else
    begin
      Exec(UninsExe, '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP-', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
    end;
  end;
end;

function InitializeSetup(): Boolean;
var
  Existing: TInstallRecord;
  Choice: Integer;
  ResultCode: Integer;
  PromptCount: Integer;
  VersionCmp: Integer;
begin
  Result := True;

  // 1. Detect existing installation across both HKCU and HKLM (skip prompt in silent/automated mode)
  if not WizardSilent then
  begin
    Existing := FindExistingInstall();
    if Existing.Found and FileExists(Existing.ExePath) then
    begin
      VersionCmp := CompareVersions(Existing.Version, '{#MyAppVersion}');
      if VersionCmp >= 0 then
      begin
        Choice := MsgBox(
          '{#MyAppName} ' + Existing.Version + ' is already installed on this computer.' + #13#10 +
          'Location: ' + Existing.InstallDir + #13#10#13#10 +
          '• Click YES to open {#MyAppName} now.' + #13#10 +
          '• Click NO to repair / reinstall {#MyAppName}.' + #13#10 +
          '• Click CANCEL to exit Setup.',
          mbInformation,
          MB_YESNOCANCEL
        );

        if Choice = IDYES then
        begin
          Exec(Existing.ExePath, '', Existing.InstallDir, SW_SHOWNORMAL, ewNoWait, ResultCode);
          Result := False;
          Exit;
        end
        else if Choice = IDCANCEL then
        begin
          Result := False;
          Exit;
        end;
        // IDNO -> continue with clean repair / reinstall
      end;
    end;
  end;

  // 2. Ensure no running DMAcquire instance locks the binary
  PromptCount := 0;
  while IsAppRunning('{#MyAppExeName}') do
  begin
    Inc(PromptCount);
    if MsgBox('{#MyAppName} is currently running.' + #13#10#13#10 +
              'Please close all instances before continuing with the installation.',
              mbConfirmation, MB_OKCANCEL) = IDCANCEL then
    begin
      Result := False;
      Exit;
    end;
    if PromptCount >= 5 then
    begin
      Result := False;
      Exit;
    end;
  end;
end;

// Before copying new files, automatically remove any conflicting duplicate or legacy-path installation
procedure CurStepChanged(CurStep: TSetupStep);
var
  UserRec, MachineRec: TInstallRecord;
  TargetDir: string;
begin
  if CurStep = ssInstall then
  begin
    TargetDir := RemoveBackslashUnlessRoot(ExpandConstant('{app}'));
    UserRec := ReadInstallFromHive(HKCU);
    MachineRec := ReadInstallFromHive(HKLM);

    // If installing per-user (HKCU) and a legacy machine-wide (HKLM) copy exists, remove the HKLM duplicate
    if (not IsAdminInstallMode) and MachineRec.Found then
    begin
      CleanLegacyInstall(MachineRec);
    end;

    // If installing machine-wide (HKLM) and a per-user (HKCU) copy exists, remove the HKCU duplicate
    if IsAdminInstallMode and UserRec.Found then
    begin
      CleanLegacyInstall(UserRec);
    end;

    // If an older copy exists in a different folder within the same hive, clean it before installing
    if (not IsAdminInstallMode) and UserRec.Found and
       (CompareText(UserRec.InstallDir, TargetDir) <> 0) then
    begin
      CleanLegacyInstall(UserRec);
    end;

    if IsAdminInstallMode and MachineRec.Found and
       (CompareText(MachineRec.InstallDir, TargetDir) <> 0) then
    begin
      CleanLegacyInstall(MachineRec);
    end;
  end;
end;

function InitializeUninstall(): Boolean;
begin
  Result := True;
  while IsAppRunning('{#MyAppExeName}') do
  begin
    if MsgBox('{#MyAppName} is currently running.' + #13#10#13#10 +
              'Please close all instances before proceeding with the uninstallation.',
              mbConfirmation, MB_OKCANCEL) = IDCANCEL then
    begin
      Result := False;
      Exit;
    end;
  end;
end;
