[Setup]
#include "signing.iss"
UninstallDisplayIcon={app}\CoastYouth Retail STORE OPS.exe
AppId={{A302D8B1-4C13-4DED-9B51-E64922F1A973}
AppName=CoastYouth Retail STORE OPS
AppVersion=1.12.0
AppPublisher=CoastYouth Retail
DefaultDirName={localappdata}\Programs\CoastYouthRetailStoreOps
DefaultGroupName=CoastYouth Retail
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=CoastYouth-Retail-STORE-OPS-Setup-v1.12.0
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupLogging=yes
SetupIconFile=..\assets\store-ops.ico
DisableProgramGroupPage=yes
[Files]
Source: "..\dist\CoastYouth Retail STORE OPS.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\assets\print-order-manager.ico"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{group}\CoastYouth Retail STORE OPS"; Filename: "{app}\CoastYouth Retail STORE OPS.exe"; Check: ShowOps
Name: "{group}\Configure STORE OPS connection"; Filename: "{app}\CoastYouth Retail STORE OPS.exe"; Parameters: "--configure"; Check: ShowOps
Name: "{userdesktop}\CoastYouth Retail STORE OPS"; Filename: "{app}\CoastYouth Retail STORE OPS.exe"; Check: ShowOps
Name: "{group}\Print Shop Order Manager"; Filename: "{app}\CoastYouth Retail STORE OPS.exe"; Parameters: "--print-orders"; IconFilename: "{app}\print-order-manager.ico"; Check: ShowOrders
Name: "{userdesktop}\Print Shop Order Manager"; Filename: "{app}\CoastYouth Retail STORE OPS.exe"; Parameters: "--print-orders"; IconFilename: "{app}\print-order-manager.ico"; Check: ShowOrders
[Run]
Filename: "{app}\CoastYouth Retail STORE OPS.exe"; Description: "Open CoastYouth Retail STORE OPS"; Flags: postinstall nowait skipifsilent; Check: AllowAutoLaunch

[Code]
function ShowOrders: Boolean;
begin
 Result := (ExpandConstant('{param:SHOWORDERS|0}') = '1') or (GetPreviousData('Orders', '0') = '1');
end;

function ShowOps: Boolean;
begin
 Result := (ExpandConstant('{param:SHOWOPS|0}') = '1') or (GetPreviousData('Ops', '0') = '1') or not ShowOrders;
end;

procedure RegisterPreviousData(PreviousDataKey: Integer);
begin
 if ShowOrders then SetPreviousData(PreviousDataKey, 'Orders', '1');
 if ShowOps then SetPreviousData(PreviousDataKey, 'Ops', '1');
end;

function AllowAutoLaunch: Boolean;
begin
 Result := ShowOps and (ExpandConstant('{param:FROMCOMPUTERSETUP|0}') <> '1');
end;
