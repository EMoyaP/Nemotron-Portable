$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$path=$env:UGIA_TERMINAL_WORKSPACE
$shell=$env:UGIA_TERMINAL_SHELL
if ($shell -notin @('Windows PowerShell','CMD') -or -not $path -or -not (Test-Path -LiteralPath $path -PathType Container)) {exit 1}
$owner=New-Object System.Windows.Forms.Form
$owner.TopMost=$true
$owner.ShowInTaskbar=$false
$owner.Size=New-Object System.Drawing.Size(1,1)
$owner.StartPosition='CenterScreen'
try {
    $owner.Show()
    $message=@("Abrir $shell en esta carpeta?", "", $path, "", "Consola MANUAL, con tus permisos normales de Windows, fuera del sandbox de agentes. Escribe comandos solo si confias en ellos. El agente no puede escribir en esta consola. Cierra la ventana cuando termines.") -join [Environment]::NewLine
    if ([System.Windows.Forms.MessageBox]::Show($owner,$message,'UG.IA Studio - Terminal manual',[System.Windows.Forms.MessageBoxButtons]::YesNo,[System.Windows.Forms.MessageBoxIcon]::Warning,[System.Windows.Forms.MessageBoxDefaultButton]::Button2) -ne [System.Windows.Forms.DialogResult]::Yes) {exit 2}
    exit 0
} finally {$owner.Dispose()}
