param([ValidateRange(1024,131072)][int]$Context=32768,[ValidateRange(-1,40)][int]$GpuLayers=-1,[switch]$NoDiskCache,[switch]$KvQ8,[ValidateSet('Auto','Hybrid','Stable','CPU')][string]$MoeProfile='Auto',[ValidateRange(0,2048)][int]$ExpertCacheMiB=0)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$cfg=Get-Content -LiteralPath (Join-Path $root 'studio-config.json') -Raw|ConvertFrom-Json
if ($cfg.schema -ne 2 -or $cfg.runtime_tag -ne 'b12973') {throw 'Ejecuta INSTALAR-UGIA-STUDIO.cmd para migrar a Qwen4.'}
$selected=$cfg.models|Where-Object {$_.id -eq 'qwen4'}|Select-Object -First 1
$ctx=if ($PSBoundParameters.ContainsKey('Context')) {$Context} else {[int]$cfg.context}
 . (Join-Path $PSScriptRoot 'moe-profile.ps1')
$freeVram=if ($cfg.runtime -eq 'cuda12' -and $MoeProfile -notin @('CPU','Stable') -and $GpuLayers -ne 0) {Get-UGIAFreeVram} else {0}
$profile=Get-UGIAExpertProfile -Requested $MoeProfile -Runtime $cfg.runtime -InstalledLayers ([int]$cfg.gpu_layers) -ExplicitLayers $GpuLayers -FreeMiB $freeVram -ExpertCacheMiB $ExpertCacheMiB
$stable=Get-UGIAExpertProfile -Requested Stable -Runtime $cfg.runtime -InstalledLayers ([int]$cfg.gpu_layers) -ExplicitLayers $GpuLayers
if ($MoeProfile -eq 'Hybrid' -and $profile.Name -ne 'Hybrid') {Write-Warning 'Perfil Hybrid no disponible con la GPU o VRAM actual; se usara el perfil seguro.'}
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
$slotArgs=''; $baseFingerprint=''
if (-not $NoDiskCache) {
    try {
        $kvPath=Join-Path $data 'kv-cache'
        New-Item -ItemType Directory -Force -Path $kvPath | Out-Null
        if ((Get-Item -LiteralPath $kvPath).Attributes -band [IO.FileAttributes]::ReparsePoint) {throw 'Cache must not be a junction or symlink.'}
        $identity=@($cfg.runtime_tag,$cfg.runtime,$ctx,$cacheType)
        foreach ($file in (@($cfg.shards)+@($cfg.projector))) {
            $item=Get-Item -LiteralPath (Join-Path $models $file.file)
            $identity+=@($file.sha256,$item.Length,$item.LastWriteTimeUtc.Ticks)
        }
        $runtimeItem=Get-Item -LiteralPath $cfg.server
        $identity+=@($runtimeItem.Length,$runtimeItem.LastWriteTimeUtc.Ticks)
        $baseFingerprint=($identity -join '|')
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
    function Start-LocalModel($chosen) {
        $env:UGIA_MOE_PROFILE=$chosen.Name
        $env:UGIA_MOE_CACHE_MIB=[string]$chosen.CacheMiB
        $env:UGIA_GPU_LAYERS=[string]$chosen.Layers
        if ($env:UGIA_KV_DISK -eq '1') {$env:UGIA_KV_FINGERPRINT=$baseFingerprint+'|'+$chosen.Args}
        $arguments="-m ""$gguf"" --mmproj ""$proj"" --host 127.0.0.1 --port 8080 -c $ctx --no-mmproj-offload --alias qwen4-local --jinja --flash-attn auto --parallel 1 --cache-ram 0 -ctk $cacheType -ctv $cacheType$slotArgs"+$chosen.Args
        $suffix=if ($chosen.Name -eq 'Hybrid') {'-hybrid'} else {''}
        Write-Host "Qwen4: perfil $($chosen.Name), contexto $ctx, capas GPU $($chosen.Layers), cache expertos $($chosen.CacheMiB) MiB (solicitada)."
        $serverProcess=Start-Process -FilePath $cfg.server -ArgumentList $arguments -WorkingDirectory (Split-Path -Parent $cfg.server) -PassThru -RedirectStandardOutput (Join-Path $data "llm-out$suffix.log") -RedirectStandardError (Join-Path $data "llm-error$suffix.log")
        try {
            Wait-Ready $serverProcess 'http://127.0.0.1:8080/health' 600
            return $serverProcess
        } catch {
            $serverProcess.Refresh()
            if (-not $serverProcess.HasExited) {Stop-Process -Id $serverProcess.Id -ErrorAction SilentlyContinue}
            if (-not $serverProcess.WaitForExit(15000)) {throw 'No se pudo detener el servidor. Cierra el proceso antes de reintentar.'}
            throw
        }
    }
    Write-Host "Memory Engine: SSD cache $($env:UGIA_KV_DISK), KV $cacheType, 1 active slot; VRAM libre detectada $freeVram MiB."
    try {
        $p=Start-LocalModel $profile
    } catch {
        if ($profile.Name -ne 'Hybrid') {throw}
        if (Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue) {throw 'El puerto sigue ocupado; no se iniciara un segundo motor.'}
        Write-Warning 'Inicio Hybrid fallido. Consulta data/llm-error-hybrid.log. Reintentando con el perfil Stable.'
        $p=Start-LocalModel $stable
    }
    $processes+= $p
    $p=Start-Process -FilePath $cfg.python -ArgumentList ('"'+(Join-Path $root 'app.py')+'"') -WorkingDirectory $root -PassThru
    $processes+= $p; Wait-Ready $p 'http://127.0.0.1:8765/api/status' 30
    Start-Process 'http://127.0.0.1:8765'
    Write-Host 'UGIA Studio en ejecución. Pulsa Intro para cerrar y liberar recursos.'
    [void](Read-Host)
} finally {
    foreach ($p in $processes) {if (-not $p.HasExited) {Stop-Process -Id $p.Id -ErrorAction SilentlyContinue}}
}
