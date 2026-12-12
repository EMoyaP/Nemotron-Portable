[Setup]
AppId=UGIA.Studio
AppName=UGIA Studio
AppVersion=0.24.7
DefaultDirName={localappdata}\UGIA Studio
DefaultGroupName=UGIA Studio
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=UGIA-Studio-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayName=UGIA Studio

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear acceso directo en el escritorio"

[Files]
Source: "..\app.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\image_runtime.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\codex_studio_agent.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\planner_engine.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\manual_terminal.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\execution_log.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\MANUAL-TERMINAL.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\model_policy.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\UI-DESIGN.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\MODEL-ARCHITECTURE.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\workspace_engine.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\explorer_engine.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\editor_engine.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\CODEX-REFERENCE.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\CODEX-SANDBOX.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\codex_responses_probe.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\codex_responses_cli.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\CODEX-RESPONSES.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\CODEX-APPSERVER.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\CODEX-NATIVE-CI.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\WINDOWS-PARITY.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\chat_store.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "pick-workspace.ps1"; DestDir: "{app}\installer"; Flags: ignoreversion
Source: "confirm-terminal.ps1"; DestDir: "{app}\installer"; Flags: ignoreversion
Source: "..\WORKSPACE.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\attachments.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\edits.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\claude_compat.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\mcp_compat.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\memory_engine.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\performance_engine.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\adaptive_engine.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\learning_engine.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\acceptance_suite.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\ACCEPTANCE.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\CONTAINER-VALIDATION.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LEARNING-ENGINE.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\calibration_engine.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\gguf_probe.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\SPECULATIVE.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\calibrate.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\CALIBRATION.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\ADVANCED-ADAPTIVE.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\moe_tune.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\vendor\llama-moe-tune\*"; DestDir: "{app}\vendor\llama-moe-tune"; Flags: ignoreversion
Source: "..\integration_setup.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\INTEGRATIONS-0.13.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\PERFORMANCE.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\agent_runtime.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\agent_protocol.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\agent_transport.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\agent_team.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\worktree_engine.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\writing_team.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\writer_checkpoint.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\integration_engine.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\integration_cli.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\writing_team_cli.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\worktree_cli.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\WORKTREE-ENGINE.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\benchmark_team.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\execution_engine.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\build_engine.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\BUILD-ENGINE.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\checkpoint_engine.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\experience_engine.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\EXPERIENCE-ENGINE.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\context_engine.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\skill_engine.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\work_engine.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\work_cli.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\WORK-ENGINE.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\SKILL-ENGINE.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\code_intelligence.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\web_knowledge.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\document_memory.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\DOCUMENT-MEMORY.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\CODE-WEB-ENGINE.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\EXECUTION-CONTEXT.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\TEAM-ENGINE.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\RESEARCH-ROADMAP.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\agent_cli.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\AGENT-ENGINE.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\MEMORY-ENGINE.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\QA-COMPATIBILITY.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\static\*"; DestDir: "{app}\static"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\tests\*.py"; DestDir: "{app}\tests"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\ROADMAP.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\INICIAR-UGIA-STUDIO-WINDOWS.cmd"; DestDir: "{app}"; Flags: ignoreversion
Source: "bootstrap.ps1"; DestDir: "{app}\installer"; Flags: ignoreversion
Source: "diagnose.ps1"; DestDir: "{app}\installer"; Flags: ignoreversion
Source: "..\AUDIT-0.12.1.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "launch.ps1"; DestDir: "{app}\installer"; Flags: ignoreversion
Source: "moe-profile.ps1"; DestDir: "{app}\installer"; Flags: ignoreversion
Source: "parallel-profile.ps1"; DestDir: "{app}\installer"; Flags: ignoreversion
Source: "..\tests\test_parallel_profile.ps1"; DestDir: "{app}\tests"; Flags: ignoreversion
Source: "..\MOE-ENGINE.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\tests\test_moe_profile.ps1"; DestDir: "{app}\tests"; Flags: ignoreversion
Source: "requirements.txt"; DestDir: "{app}\installer"; Flags: ignoreversion
Source: "..\INSTALAR-UGIA-STUDIO.cmd"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\UGIA Studio"; Filename: "{app}\INICIAR-UGIA-STUDIO-WINDOWS.cmd"; WorkingDir: "{app}"
Name: "{userdesktop}\UGIA Studio"; Filename: "{app}\INICIAR-UGIA-STUDIO-WINDOWS.cmd"; WorkingDir: "{app}"; Tasks: desktopicon
Name: "{group}\Reparar instalación"; Filename: "{app}\INSTALAR-UGIA-STUDIO.cmd"; WorkingDir: "{app}"

[Code]
procedure CurStepChanged(CurStep: TSetupStep);
var
  Args: String;
  ResultCode: Integer;
begin
  if CurStep = ssPostInstall then
  begin
    Args := '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{app}\installer\bootstrap.ps1') + '"';
    if not Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'), Args, ExpandConstant('{app}'), SW_SHOW, ewWaitUntilTerminated, ResultCode) then
      RaiseException('No se pudo iniciar el instalador de dependencias.');
    if ResultCode <> 0 then RaiseException('Instalación incompleta. Consulta data\setup.log y ejecuta Reparar instalación.');
  end;
end;
