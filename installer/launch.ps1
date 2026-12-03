param([ValidateSet('nanbeige','clover')][string]$Model='nanbeige')
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$cfg=Get-Content -LiteralPath (Join-Path $root 'studio-config.json') -Raw|ConvertFrom-Json
$selected=$cfg.models|Where-Object {$_.id -eq $Model}|Select-Object -First 1
if (-not $selected) {throw 'Modelo no instalado.'}
$models=Join-Path $root 'models';$data=Join-Path $root 'data'
$env:NEMOTRON_MODEL='local-model';$env:NEMOTRON_LLM_PORT='8080';$env:NEMOTRON_PORT='8765'
$env:NEMOTRON_DATA=$data;$env:NEMOTRON_PROJECTS=Join-Path $data 'projects'
$env:UGIA_VISION_PORT='8082';$env:UGIA_VISION_MODEL='vision-local'
$env:HF_HUB_OFFLINE='1';$env:TRANSFORMERS_OFFLINE='1';$env:HF_HUB_DISABLE_TELEMETRY='1'
foreach ($port in @(8080,8082,8765)) {if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {throw "Puerto $port ocupado. Cierra la instancia anterior."}}
$processes=@()
function Wait-Ready($process,[string]$url,[int]$seconds) {
    for ($i=0;$i -lt $seconds;$i++) {
        $process.Refresh()
        if ($process.HasExited) {throw "Proceso detenido; revisa los logs de $data"}
        & curl.exe --silent --fail --noproxy '*' --max-time 1 --output NUL $url
        if ($LASTEXITCODE -eq 0) {return}
        Start-Sleep -Seconds 1
    }
    throw "Tiempo de espera agotado: $url"
}
try {
    $gguf=Join-Path $models $selected.file
    $args="-m ""$gguf"" --host 127.0.0.1 --port 8080 -c $($cfg.context) -ngl $($cfg.gpu_layers) --alias local-model --jinja"
    $p=Start-Process -FilePath $cfg.server -ArgumentList $args -WorkingDirectory (Split-Path -Parent $cfg.server) -PassThru -RedirectStandardOutput (Join-Path $data 'llm-out.log') -RedirectStandardError (Join-Path $data 'llm-error.log')
    $processes+= $p; Wait-Ready $p 'http://127.0.0.1:8080/health' 600
    $vision=Join-Path $models $cfg.vision.file;$proj=Join-Path $models $cfg.projector.file
    $args="-m ""$vision"" --mmproj ""$proj"" --host 127.0.0.1 --port 8082 -c 8192 -ngl 0 --no-mmproj-offload --alias vision-local --jinja"
    $p=Start-Process -FilePath $cfg.server -ArgumentList $args -WorkingDirectory (Split-Path -Parent $cfg.server) -PassThru -RedirectStandardOutput (Join-Path $data 'vision-out.log') -RedirectStandardError (Join-Path $data 'vision-error.log')
    $processes+= $p; Wait-Ready $p 'http://127.0.0.1:8082/health' 600
    $p=Start-Process -FilePath $cfg.python -ArgumentList ('"'+(Join-Path $root 'app.py')+'"') -WorkingDirectory $root -PassThru
    $processes+= $p; Wait-Ready $p 'http://127.0.0.1:8765/api/status' 30
    Start-Process 'http://127.0.0.1:8765'
    Write-Host 'UGIA Studio en ejecución. Pulsa Intro para cerrar y liberar recursos.'
    [void](Read-Host)
} finally {
    foreach ($p in $processes) {if (-not $p.HasExited) {Stop-Process -Id $p.Id -ErrorAction SilentlyContinue}}
}
