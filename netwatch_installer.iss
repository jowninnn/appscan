; ============================================================
; Netwatch - Script de Instalação (Inno Setup)
; ============================================================
; Para compilar este instalador:
; 1. Baixe o Inno Setup em: https://jrsoftware.org/isinfo.php
; 2. Abra este arquivo .iss no Inno Setup Compiler
; 3. Clique em "Build > Compile" (ou Ctrl+F9)
; 4. O instalador será gerado na pasta "Output"
; ============================================================

#define MyAppName "Netwatch"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Netwatch"
#define MyAppURL "https://github.com/jowninnn/appscan"
#define MyAppExeName "Netwatch.exe"

[Setup]
; Identificador único da aplicação (NÃO ALTERAR)
AppId={{A1B2C3D4-E5F6-7890-ABCD-EF1234567890}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
; Pasta onde o instalador compilado será salvo
OutputDir=.\installer_output
OutputBaseFilename=Netwatch_Setup_v{#MyAppVersion}
; Ícone do instalador (comentado pois não temos um .ico)
; SetupIconFile=netwatch.ico
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
; Requisitos
PrivilegesRequired=admin
; Aparência
WizardImageStretch=no
DisableProgramGroupPage=yes

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na &Área de Trabalho"; GroupDescription: "Atalhos adicionais:"; Flags: unchecked
Name: "startupicon"; Description: "Iniciar Netwatch ao ligar o &computador"; GroupDescription: "Inicialização:"; Flags: unchecked

[Files]
; Copia o executável e todos os arquivos internos
Source: "dist\Netwatch\Netwatch.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\Netwatch\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
; Atalho no Menu Iniciar
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Comment: "Monitor de Rede Local"
; Atalho na Área de Trabalho (opcional)
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon; Comment: "Monitor de Rede Local"
; Atalho para Desinstalar
Name: "{group}\Desinstalar {#MyAppName}"; Filename: "{uninstallexe}"
; Atalho na Inicialização do Windows (opcional)
Name: "{userstartup}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: startupicon

[Run]
; Pergunta se quer executar após instalar
Filename: "{app}\{#MyAppExeName}"; Description: "Iniciar o {#MyAppName} agora"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Remove o banco de dados na desinstalação
Type: files; Name: "{app}\network_monitor.db"

[Code]
// Adiciona regra no Firewall do Windows para permitir conexões
procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
begin
  if CurStep = ssPostInstall then
  begin
    // Adiciona exceção no firewall para o Netwatch
    Exec('netsh', 'advfirewall firewall add rule name="Netwatch" dir=in action=allow program="' + ExpandConstant('{app}\{#MyAppExeName}') + '" enable=yes profile=private,domain', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  end;
end;

// Remove regra do firewall na desinstalação
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  ResultCode: Integer;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    Exec('netsh', 'advfirewall firewall delete rule name="Netwatch"', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  end;
end;
