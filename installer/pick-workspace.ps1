$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$owner=New-Object System.Windows.Forms.Form
$owner.TopMost=$true
$owner.ShowInTaskbar=$false
$owner.Size=New-Object System.Drawing.Size(1,1)
$owner.StartPosition='CenterScreen'
$dialog=New-Object System.Windows.Forms.FolderBrowserDialog
$dialog.Description='UGIA Studio: selecciona una carpeta de desarrollo local de confianza.'
$dialog.ShowNewFolderButton=$true
try {
    $owner.Show()
    if ($env:UGIA_PICK_INITIAL -and (Test-Path -LiteralPath $env:UGIA_PICK_INITIAL -PathType Container)) {$dialog.SelectedPath=$env:UGIA_PICK_INITIAL}
    if ($dialog.ShowDialog($owner) -ne [System.Windows.Forms.DialogResult]::OK) {exit 2}
    $path=$dialog.SelectedPath
    $message="Autorizar lectura y propuestas de escritura de UGIA Studio en esta carpeta durante la sesion actual?`n`n$path`n`nCada modificacion requiere aprobacion. No selecciones carpetas sensibles."
    if ([System.Windows.Forms.MessageBox]::Show($owner,$message,'UGIA Studio',[System.Windows.Forms.MessageBoxButtons]::YesNo,[System.Windows.Forms.MessageBoxIcon]::Warning,[System.Windows.Forms.MessageBoxDefaultButton]::Button2) -ne [System.Windows.Forms.DialogResult]::Yes) {exit 2}
    [Console]::WriteLine([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($path)))
} finally {
    $dialog.Dispose()
    $owner.Dispose()
}
