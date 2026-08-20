; ============================================================
;  Script do Inno Setup para o FitGest
;  Gera um instalador de verdade: atalhos, desinstalador, etc.
;
;  COMO USAR:
;  1. Instala o Inno Setup (gratis): https://jrsoftware.org/isdl.php
;  2. Gera o FitGest.exe primeiro com o PyInstaller (o de sempre)
;  3. Abre este ficheiro (fitgest_installer.iss) com o Inno Setup
;  4. Clica em "Compile" (ou Ctrl+F9)
;  5. O instalador final aparece na pasta Output\
;
;  IMPORTANTE: este script assume que a pasta dist\ (criada pelo
;  PyInstaller) esta ao lado deste ficheiro .iss, dentro da pasta
;  fitgest. Ajusta os caminhos abaixo se a tua estrutura for diferente.
; ============================================================

#define MyAppName "FitGest"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "FitGest"
#define MyAppExeName "FitGest.exe"

[Setup]
AppId={{8F2C1A4E-9B3D-4E7A-BC12-FITGEST00001}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
; Instala sem precisar de ser administrador (fica na pasta do
; utilizador). Evita o aviso do UAC e problemas de permissao para
; o programa escrever o fitgest.db ao lado do .exe.
PrivilegesRequired=lowest
OutputDir=Output
OutputBaseFilename=FitGest_Instalador
SetupIconFile=assets\branding\fitgest_icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes

[Languages]
Name: "portuguese"; MessagesFile: "compiler:Languages\Portuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho no Ambiente de Trabalho"; GroupDescription: "Atalhos adicionais:"

[Files]
; O .exe principal, gerado pelo PyInstaller
Source: "dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion

; Se tiveres outros ficheiros que precisem de ir junto (fora do que
; ja esta empacotado dentro do .exe com --add-data), adiciona aqui.
; Exemplo, caso precises:
; Source: "assets\branding\*"; DestDir: "{app}\assets\branding"; Flags: ignoreversion recursesubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Desinstalar {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Abrir o {#MyAppName} agora"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Pergunta implicita: ao desinstalar, os dados (fitgest.db, ativacao.json,
; logos, faturas) ficam guardados na mesma pasta do programa. Por padrao
; NAO apagamos esses dados na desinstalacao, para nao perderes o historico
; de um cliente por engano. Se um dia quiseres apagar tudo tambem, descomenta
; a linha abaixo.
; Type: filesandordirs; Name: "{app}"
