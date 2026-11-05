; =====================================================================
; DMAcquire - Professional Windows Installer Script
; Application: DMAcquire (Data Acquisition System)
; Publisher:   FIKRAFORGE (https://www.fikraforge.com)
; Design:      Modern Liquid / Windows 11 Dynamic Fluent Theme
; Target:      Windows 10 / Windows 11 (x64)
; =====================================================================

#define MyAppName "DMAcquire"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "FIKRAFORGE"
#define MyAppURL "https://www.fikraforge.com/"
#define MyAppSupportURL "https://www.fikraforge.com/"
#define MyAppExeName "DMAcquire.exe"
#define MyAppAssocName "DMAcquire Experiment Data"
#define MyAppAssocExt ".dma"
#define MyAppAssocKey "DMAcquire.DataFile"
#define MyAppCopyright "Copyright (C) 2026 FIKRAFORGE. All rights reserved."

#define InstallerDir SourcePath
#define AssetsDir InstallerDir + "assets"
#define ProjectDir InstallerDir + ".."
#define DistDir ProjectDir + "\dist"

[Setup]
; Unique application GUID
AppId={{836B11E8-7ED7-4635-850C-6EAC6CA01C6D}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppSupportURL}
AppUpdatesURL={#MyAppURL}
AppCopyright={#MyAppCopyright}

; Installation directories
DefaultDirName={autopf}\FIKRAFORGE\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes

; Architecture: 64-bit native on x64 and ARM64 emulation
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

; Privilege settings: lowest required, allows elevation choice
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog

; Output configuration
OutputDir={#DistDir}
OutputBaseFilename=DMAcquire-{#MyAppVersion}-Setup
SetupIconFile={#AssetsDir}\app_icon.ico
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
RestartApplications=no
ChangesAssociations=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; Main application executable
Source: "{#DistDir}\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
; Application assets required at runtime for reports and dialogs
Source: "{#ProjectDir}\LOGO ICON.png"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#ProjectDir}\app_icon.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#AssetsDir}\app_icon.ico"; DestDir: "{app}\assets"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon; IconFilename: "{app}\{#MyAppExeName}"

[Registry]
; Register .dma file association
Root: HKA; Subkey: "Software\Classes\{#MyAppAssocExt}"; ValueType: string; ValueName: ""; ValueData: "{#MyAppAssocKey}"; Flags: uninsdeletevalue
Root: HKA; Subkey: "Software\Classes\{#MyAppAssocExt}\OpenWithProgids"; ValueType: string; ValueName: "{#MyAppAssocKey}"; ValueData: ""; Flags: uninsdeletevalue
Root: HKA; Subkey: "Software\Classes\{#MyAppAssocKey}"; ValueType: string; ValueName: ""; ValueData: "{#MyAppAssocName}"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\{#MyAppAssocKey}\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\{#MyAppExeName},0"
Root: HKA; Subkey: "Software\Classes\{#MyAppAssocKey}\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" ""%1"""

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent

[Code]
// Helper function to check if DMAcquire is running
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
    // If WMI query fails, proceed gracefully
    Result := False;
  end;
end;

function InitializeSetup(): Boolean;
var
  PromptCount: Integer;
begin
  Result := True;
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

function InitializeUninstall(): Boolean;
begin
  Result := True;
  while IsAppRunning('{#MyAppExeName}') do
  begin
    if MsgBox('{#MyAppName} is currently running.' + #13#10#13#10 +
              'Please close all instances before proceeding with the uninstallation.',
              mbConfirmation, mb_OKCANCEL) = IDCANCEL then
    begin
      Result := False;
      Exit;
    end;
  end;
end;
