param([ValidateRange(1024,131072)][int]$Context=32768,[ValidateRange(-1,40)][int]$GpuLayers=-1,[switch]$NoDiskCache,[switch]$KvQ8)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$cfg=Get-Content -LiteralPath (Join-Path $root 'studio-config.json') -Raw|ConvertFrom-Json
if ($cfg.schema -ne 2 -or $cfg.runtime_tag -ne 'b12973') {throw 'Ejecuta INSTALAR-UGIA-STUDIO.cmd para migrar a Qwen4.'}
$selected=$cfg.models|Where-Object {$_.id -eq 'qwen4'}|Select-Object -First 1
$ctx=if ($PSBoundParameters.ContainsKey('Context')) {$Context} else {[int]$cfg.context}
$layers=if ($GpuLayers -ge 0) {$GpuLayers} else {[int]$cfg.gpu_layers}
if (-not $selected) {throw 'Modelo no instalado.'}
$models=Join-Path $root 'models';$data=Join-Path $root 'data'
foreach ($file in (@($cfg.shards)+@($cfg.projector))) {if (-not (Test-Path -LiteralPath (Join-Path $models $file.file))) {throw "Archivo faltante: $($file.file). Repara la instalación."}}
$env:NEMOTRON_MODEL='qwen4-local';$env:NEMOTRON_LLM_PORT='8080';$env:NEMOTRON_PORT='8765'
$env:NEMOTRON_DATA=$data;$env:NEMOTRON_PROJECTS=Join-Path $data 'projects'
$env:UGIA_VISION_PORT='8080';$env:UGIA_VISION_MODEL='qwen4-local'
$env:HF_HUB_OFFLINE='1';$env:TRANSFORMERS_OFFLINE='1';$env:HF_HUB_DISABLE_TELEMETRY='1'
foreach ($port in @(8080,8765)) {if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {throw "Puerto $port ocupado. Cierra la instancia anterior."}}
$processes=@()
# Ephemeral local authentication protects the slot management endpoints.
$env:UGIA_LLM_API_KEY=[Guid]::NewGuid().ToString('N')+[Guid]::NewGuid().ToString('N')
$env:LLAMA_API_KEY=$env:UGIA_LLM_API_KEY
$env:UGIA_KV_DISK='0'; $env:UGIA_KV_FINGERPRINT=''
$cacheType=if ($KvQ8) {'q8_0'} else {'f16'}
$slotArgs=''
if (-not $NoDiskCache) {
    try {
        $kvPath=Join-Path $data 'kv-cache'
        New-Item -ItemType Directory -Force -Path $kvPath | Out-Null
        if ((Get-Item -LiteralPath $kvPath).Attributes -band [IO.FileAttributes]::ReparsePoint) {throw 'Cache must not be a junction or symlink.'}
        $identity=@($cfg.runtime_tag,$cfg.runtime,$ctx,$layers,$cacheType)
        foreach ($file in (@($cfg.shards)+@($cfg.projector))) {
            $item=Get-Item -LiteralPath (Join-Path $models $file.file)
            $identity+=@($file.sha256,$item.Length,$item.LastWriteTimeUtc.Ticks)
        }
        $runtimeItem=Get-Item -LiteralPath $cfg.server
        $identity+=@($runtimeItem.Length,$runtimeItem.LastWriteTimeUtc.Ticks)
        $env:UGIA_KV_FINGERPRINT=($identity -join '|')
        $env:UGIA_KV_DISK='1'
        $slotArgs=' --slot-save-path "'+$kvPath+'"'
    } catch {Write-Warning 'SSD cache unavailable; using normal inference.'}
}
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
    $proj=Join-Path $models $cfg.projector.file
    $args="-m ""$gguf"" --mmproj ""$proj"" --host 127.0.0.1 --port 8080 -c $ctx -ngl $layers --no-mmproj-offload --alias qwen4-local --jinja --flash-attn auto --parallel 1 --cache-ram 0 -ctk $cacheType -ctv $cacheType$slotArgs"
    Write-Host "Memory Engine: SSD cache $($env:UGIA_KV_DISK), KV $cacheType, 1 active slot."
    Write-Host "Qwen4-35B-A3B: contexto $ctx, capas GPU $layers, texto y visión en un motor."
    $p=Start-Process -FilePath $cfg.server -ArgumentList $args -WorkingDirectory (Split-Path -Parent $cfg.server) -PassThru -RedirectStandardOutput (Join-Path $data 'llm-out.log') -RedirectStandardError (Join-Path $data 'llm-error.log')
    $processes+= $p; Wait-Ready $p 'http://127.0.0.1:8080/health' 600
    $p=Start-Process -FilePath $cfg.python -ArgumentList ('"'+(Join-Path $root 'app.py')+'"') -WorkingDirectory $root -PassThru
    $processes+= $p; Wait-Ready $p 'http://127.0.0.1:8765/api/status' 30
    Start-Process 'http://127.0.0.1:8765'
    Write-Host 'UGIA Studio en ejecución. Pulsa Intro para cerrar y liberar recursos.'
    [void](Read-Host)
} finally {
    foreach ($p in $processes) {if (-not $p.HasExited) {Stop-Process -Id $p.Id -ErrorAction SilentlyContinue}}
}
