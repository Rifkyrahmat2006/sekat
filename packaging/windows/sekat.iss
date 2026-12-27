; Inno Setup: ISCC /DVersi=0.2.0 packaging\windows\sekat.iss
[Setup]
AppId={{6E0C7B52-6B1C-4C55-9C43-8A3F5D0E21B7}
AppName=Sekat
AppVersion={#Versi}
AppPublisher=Rifkyrahmat2006
AppPublisherURL=https://github.com/Rifkyrahmat2006/sekat
DefaultDirName={localappdata}\Programs\Sekat
DisableProgramGroupPage=yes
DisableDirPage=yes
; Per pengguna, jadi tidak butuh hak administrator.
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.22000
LicenseFile=..\..\LICENSE
SetupIconFile=..\..\build\sekat.ico
UninstallDisplayIcon={app}\sekat.exe
OutputDir=..\..\dist
OutputBaseFilename=sekat-{#Versi}-windows-x64-setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Files]
Source: "..\..\dist\Sekat\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{userprograms}\Sekat"; Filename: "{app}\sekat.exe"

[Run]
Filename: "{app}\sekat.exe"; Description: "Buka Sekat"; Flags: nowait postinstall skipifsilent
