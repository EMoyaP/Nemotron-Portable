param(
    [Parameter(Mandatory = $true)]
    [string]$Root
)

$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path -LiteralPath $Root).Path
$totalRamGiB = [math]::Round(((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB), 1)
$availableRamGiB = [math]::Round(((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory * 1KB / 1GB), 1)
$cpuName = (Get-CimInstance Win32_Processor | Select-Object -First 1 -ExpandProperty Name).Trim()
$logicalCores = (Get-CimInstance Win32_ComputerSystem).NumberOfLogicalProcessors
$gpus = Get-CimInstance Win32_VideoController | ForEach-Object {
    $vram = if ($_.AdapterRAM) { [math]::Round($_.AdapterRAM / 1GB, 1) } else { $null }
    if ($vram) { "$($_.Name) ($vram GB VRAM)" } else { $_.Name }
}

if ($totalRamGiB -lt 6) { $nemotronContext = 2048 }
elseif ($totalRamGiB -lt 12 -or $availableRamGiB -lt 6) { $nemotronContext = 4096 }
else { $nemotronContext = 8192 }
$env:NEMOTRON_CONTEXT = $nemotronContext

$bonsaiModel = Join-Path $Root 'bonsai\model\Ternary-Bonsai-2.5-27B-PQ2_0-mtp.gguf'
$bonsaiRuntime = Join-Path $Root 'bonsai\runtime\windows-x64\llama-server.exe'
$canBonsai = $totalRamGiB -ge 16 -and $availableRamGiB -ge 10 -and (Test-Path -LiteralPath $bonsaiModel) -and (Test-Path -LiteralPath $bonsaiRuntime)
if ($canBonsai) { $env:BONSAI_CONTEXT = if ($availableRamGiB -ge 18) { 8192 } else { 4096 } }

Clear-Host
Write-Host 'NEMOTRON PORTABLE - selector local' -ForegroundColor Cyan
Write-Host "RAM: $totalRamGiB GB total / $availableRamGiB GB disponible"
Write-Host "CPU: $cpuName ($logicalCores hilos)"
Write-Host ("GPU: " + ($gpus -join '; '))
Write-Host "Perfil Nemotron: $nemotronContext tokens"
if ($canBonsai) { Write-Host "Perfil avanzado disponible: Bonsai ($($env:BONSAI_CONTEXT) tokens, CPU local)" -ForegroundColor Green }
else { Write-Host 'Perfil avanzado: no se ofrece; falta margen seguro de RAM o el modelo Bonsai.' -ForegroundColor Yellow }
Write-Host ''
Write-Host '1. Chatbot Nemotron (perfil automatico)'
Write-Host '2. Agente local (perfil automatico)'
Write-Host '0. Salir'
$choice = (Read-Host 'Elige una opción').Trim()

switch ($choice) {
    '1' { & (Join-Path $Root 'config\iniciar-nemotron-windows.cmd'); exit $LASTEXITCODE }
    '2' {
        if ($canBonsai) {
            Write-Host 'Iniciando agente avanzado Bonsai...' -ForegroundColor Green
            & (Join-Path $Root 'INICIAR-AGENTE-BONSAI-WINDOWS.cmd')
        } else {
            Write-Host 'Iniciando agente Nemotron...' -ForegroundColor Cyan
            & (Join-Path $Root 'INICIAR-AGENTE-WINDOWS.cmd')
        }
        exit $LASTEXITCODE
    }
    default { Write-Host 'No se inicio ningun servicio.'; exit 0 }
}
