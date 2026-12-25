; Compilado por instalador/montar.py
[Setup]
#ifdef Previa
; Só para olhar as telas: não leva o programa nem mexe no Desenrola instalado.
AppId=Desenrola-previa
Uninstallable=no
CreateAppDir=yes
#else
AppId={{6E0B7C1E-5B0C-4C0E-9C55-DE5E24201A84}
#endif
AppName=Desenrola
AppVersion={#Versao}
AppPublisher=Louiz404
AppPublisherURL=https://github.com/Louiz404/Desenrola
AppSupportURL=https://github.com/Louiz404/Desenrola/issues
VersionInfoVersion={#Versao}
; Só para a pessoa que instala: não pede senha de administrador.
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\Desenrola
DisableProgramGroupPage=yes
DisableDirPage=auto
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.19041
OutputDir=..\build
OutputBaseFilename=Desenrola-Setup-{#Versao}
SetupIconFile=..\build\app\desenrola.ico
UninstallDisplayIcon={app}\desenrola.ico
UninstallDisplayName=Desenrola
; As cores e as fitas do app, claras ou escuras conforme o Windows.
#ifndef Tema
  #define Tema "dynamic"
#endif
; A prévia com /DTema=dark usa as cores escuras direto.
#define Escuro (Tema == "dark")
WizardStyle=modern {#Tema} windows11 hidebevels
WizardImageFile=..\build\arte\lateral-{#Escuro ? "escuro" : "claro"}-*.png
WizardImageFileDynamicDark=..\build\arte\lateral-escuro-*.png
WizardSmallImageFile=..\build\arte\canto-*.png
WizardSmallImageFileDynamicDark=..\build\arte\canto-*.png
WizardBackColor={#Escuro ? "#0d0e12" : "#f4f5f8"}
WizardBackColorDynamicDark=#0d0e12
WizardSmallImageBackColor={#Escuro ? "#0d0e12" : "#f4f5f8"}
WizardSmallImageBackColorDynamicDark=#0d0e12
DisableWelcomePage=no
DisableReadyPage=yes
Compression=lzma2/max
SolidCompression=yes
LZMANumBlockThreads=8
LZMAUseSeparateProcess=yes
CloseApplications=force
RestartApplications=no

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Messages]
SetupWindowTitle=Instalar o %1
WelcomeLabel1=Solte e desenrola
WelcomeLabel2=Imagens, vídeo, áudio e PDF num app só. Tudo acontece neste computador: nenhum arquivo seu é enviado.%n%nA instalação leva cerca de um minuto e não pede senha de administrador.
ClickNext=
WizardSelectDir=Onde instalar
SelectDirDesc=Pode ser em outro disco. A pasta sugerida serve para quase todo mundo.
SelectDirLabel3=Fica tudo nesta pasta, inclusive os modelos de IA:
SelectDirBrowseLabel=Para usar outra, clique em Procurar.
DiskSpaceGBLabel=Precisa de [gb] GB livres.
DiskSpaceMBLabel=Precisa de [mb] MB livres.
WizardSelectTasks=Atalho
SelectTasksDesc=O Desenrola sempre aparece no menu Iniciar.
SelectTasksLabel2=Quer um atalho também na área de trabalho?
WizardPreparing=Preparando
PreparingDesc=Só um instante.
WizardInstalling=Desenrolando
InstallingLabel=Copiando o programa. Leva cerca de um minuto.
FinishedHeadingLabel=Pronto, desenrolou
FinishedLabel=O Desenrola está no menu Iniciar.%n%nRemover fundo e Transcrever pedem para baixar um modelo na primeira vez. O resto já funciona.
FinishedLabelNoIcons=O Desenrola está instalado.
ClickFinish=
ButtonNext=&Continuar
ButtonBack=&Voltar

[Tasks]
Name: "atalho"; Description: "Criar atalho na área de trabalho"

#ifndef Previa
[InstallDelete]
; Atualização: sai o programa antigo inteiro. Ficam as pastas dados e modelos.
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\desenrola"
Type: filesandordirs; Name: "{app}\web"
Type: filesandordirs; Name: "{app}\bin"

#endif
[Files]
#ifdef Previa
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
#else
Source: "..\build\app\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
#endif

#ifndef Previa
[Icons]
Name: "{autoprograms}\Desenrola"; Filename: "{app}\python\pythonw.exe"; Parameters: "-m desenrola --janela"; WorkingDir: "{app}"; IconFilename: "{app}\desenrola.ico"; Comment: "Imagens, vídeo, áudio e PDF no seu computador"
Name: "{autodesktop}\Desenrola"; Filename: "{app}\python\pythonw.exe"; Parameters: "-m desenrola --janela"; WorkingDir: "{app}"; IconFilename: "{app}\desenrola.ico"; Tasks: atalho

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: "-m desenrola --janela"; WorkingDir: "{app}"; Description: "Abrir o Desenrola"; Flags: postinstall nowait skipifsilent
#endif

[UninstallDelete]
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\desenrola"
Type: filesandordirs; Name: "{app}\janela"
Type: files; Name: "{app}\desenrola.log"
Type: filesandordirs; Name: "{localappdata}\Desenrola\janela"

[Code]
{ Só as pastas do Desenrola: a pessoa pode ter instalado em um lugar com outras coisas dentro. }
procedure ApagarDados(Casa: String);
begin
  DelTree(Casa + '\dados', True, True, True);
  DelTree(Casa + '\modelos', True, True, True);
  DelTree(Casa + '\janela', True, True, True);
  DeleteFile(Casa + '\desenrola.log');
  RemoveDir(Casa);
end;

procedure CurUninstallStepChanged(Passo: TUninstallStep);
var
  App, Antiga: String;
begin
  App := ExpandConstant('{app}');
  Antiga := ExpandConstant('{localappdata}\Desenrola');
  if (Passo = usPostUninstall) and not UninstallSilent and
     (DirExists(App + '\dados') or DirExists(App + '\modelos') or DirExists(Antiga)) then
    if MsgBox('Apagar também o histórico, os resultados guardados no Desenrola e os modelos de IA baixados?' + #13#10#13#10 +
              'Os seus arquivos originais, nas suas pastas, não são tocados.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
    begin
      ApagarDados(App);
      ApagarDados(Antiga);
    end;
end;
