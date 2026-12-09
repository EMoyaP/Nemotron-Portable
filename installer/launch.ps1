param([ValidateRange(1024,131072)][int]$Context=32768,[ValidateRange(-1,40)][int]$GpuLayers=-1,[switch]$NoDiskCache,[switch]$KvQ8,[ValidateSet('Auto','Hybrid','Stable','CPU','AdvancedAdaptive')][string]$MoeProfile='Auto',[ValidateRange(0,3072)][int]$ExpertCacheMiB=0,[ValidateRange(0.0,1.0)][double]$ExpertCpuShare=0,[ValidateSet('mmap','none')][string]$ExpertLoadMode='mmap',[ValidateRange(0,2)][int]$ParallelAgents=0,[switch]$NoAgentCache,[ValidateRange(0,128)][int]$Threads=0,[ValidateRange(0,128)][int]$BatchThreads=0,[ValidateRange(0,8192)][int]$BatchSize=0,[ValidateRange(0,2048)][int]$MicroBatchSize=0,[switch]$ExperimentalNgram,[switch]$TextOnly,[ValidateSet('Off','NgramSimple','NgramMapK','MTP')][string]$SpeculativeMode='Off',[ValidateRange(1,4)][int]$DraftTokens=2)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$cfg=Get-Content -LiteralPath (Join-Path $root 'studio-config.json') -Raw|ConvertFrom-Json
if ($cfg.schema -ne 2 -or $cfg.runtime_tag -ne 'b12973') {throw 'Ejecuta INSTALAR-UGIA-STUDIO.cmd para migrar a Qwen4.'}
$selected=$cfg.models|Where-Object {$_.id -eq 'qwen4'}|Select-Object -First 1
$ctx=if ($PSBoundParameters.ContainsKey('Context')) {$Context} else {[int]$cfg.context}
if ($ExperimentalNgram) {
    if ($SpeculativeMode -notin @('Off','NgramSimple')) {throw 'Conflicting speculative modes.'}
    $SpeculativeMode='NgramSimple'
    $TextOnly=$true
    Write-Warning 'Legacy ExperimentalNgram now uses the isolated text-only experiment.'
}
if ($SpeculativeMode -ne 'Off' -and -not $TextOnly) {throw 'Experimental speculative decoding requires -TextOnly. Restart normally for vision.'}
if ($TextOnly) {
    if ($ParallelAgents -eq 2) {throw 'Text-only experiment requires a single slot.'}
    $ParallelAgents=1
    $NoDiskCache=$true
    $NoAgentCache=$true
}
 . (Join-Path $PSScriptRoot 'moe-profile.ps1')
$freeVram=if ($cfg.runtime -eq 'cuda12' -and $MoeProfile -notin @('CPU','Stable') -and $GpuLayers -ne 0) {Get-UGIAFreeVram} else {0}
$stable=Get-UGIAExpertProfile -Requested Stable -Runtime $cfg.runtime -InstalledLayers ([int]$cfg.gpu_layers) -ExplicitLayers $GpuLayers
if (-not $selected) {throw 'Modelo no instalado.'}
$models=Join-Path $root 'models';$data=Join-Path $root 'data'
foreach ($file in (@($cfg.shards)+@($cfg.projector))) {if (-not (Test-Path -LiteralPath (Join-Path $models $file.file))) {throw "Archivo faltante: $($file.file). Repara la instalación."}}
if ($SpeculativeMode -eq 'MTP') {
    $shardPaths=@($cfg.shards|ForEach-Object {Join-Path $models $_.file})
    & $cfg.python (Join-Path $root 'gguf_probe.py') --require-mtp @shardPaths
    if ($LASTEXITCODE -ne 0) {throw 'MTP head metadata not confirmed. No new model downloaded; restart with -SpeculativeMode Off.'}
}
. (Join-Path $PSScriptRoot 'parallel-profile.ps1')
$freeRamGiB=0
try {$freeRamGiB=(Get-CimInstance Win32_OperatingSystem -ErrorAction Stop).FreePhysicalMemory/1MB} catch {Write-Warning 'RAM libre no disponible; un slot.'}
$cpuNames=@()
$gpuNames=@()
try {$cpuNames=@(Get-CimInstance Win32_Processor | ForEach-Object {$_.Name})} catch {}
try {$gpuNames=@(Get-CimInstance Win32_VideoController | ForEach-Object {$_.Name})} catch {}
$weightBytes=0
foreach ($file in (@($cfg.shards)+@($cfg.projector))) {$weightBytes+=(Get-Item -LiteralPath (Join-Path $models $file.file)).Length}
$totalVram=0
if ($MoeProfile -eq 'AdvancedAdaptive') {
    if ($ParallelAgents -eq 2 -or $TextOnly -or $SpeculativeMode -ne 'Off' -or $KvQ8 -or $ctx -ne 16384) {throw 'AdvancedAdaptive calibration requires 16384 context, f16 KV, vision loaded, one slot and speculative decoding off.'}
    $sample=Get-UGIAVramSample
    if ($null -eq $sample) {throw 'NVIDIA telemetry unavailable; use Hybrid.'}
    $totalVram=$sample.TotalMiB
    $freeVram=$sample.FreeMiB
    if ($sample.TemperatureC -ge 80) {throw 'GPU already at or above the experimental thermal threshold.'}
    $ParallelAgents=1
    $NoDiskCache=$true
    Write-Warning 'AdvancedAdaptive is an experimental candidate. Observe live RAM/VRAM/temperature; stop if limits are exceeded. No automatic promotion.'
}
$profile=Get-UGIAExpertProfile -Requested $MoeProfile -Runtime $cfg.runtime -InstalledLayers ([int]$cfg.gpu_layers) -ExplicitLayers $GpuLayers -FreeMiB $freeVram -ExpertCacheMiB $ExpertCacheMiB -TotalMiB $totalVram -FreeRamGiB $freeRamGiB -WeightGiB ($weightBytes/1GB) -ExpertCpuShare $ExpertCpuShare -ExpertLoadMode $ExpertLoadMode
if ($MoeProfile -eq 'Hybrid' -and $profile.Name -ne 'Hybrid') {Write-Warning 'Perfil Hybrid no disponible con la GPU o VRAM actual; se usara el perfil seguro.'}
$slots=Get-UGIAParallelSlots -Requested $ParallelAgents -Context $ctx -TotalRamGiB ([double]$cfg.ram_gib) -FreeRamGiB $freeRamGiB -WeightGiB ($weightBytes/1GB)
if ($ParallelAgents -eq 2 -and $slots -ne 2) {Write-Warning 'Recursos insuficientes para dos slots; usando uno.'}
$env:NEMOTRON_MODEL='qwen4-local';$env:NEMOTRON_LLM_PORT='8080';$env:NEMOTRON_PORT='8765'
$env:NEMOTRON_DATA=$data;$env:NEMOTRON_PROJECTS=Join-Path $data 'projects'
$env:UGIA_VISION_PORT=if ($TextOnly) {'0'} else {'8080'};$env:UGIA_VISION_MODEL=if ($TextOnly) {''} else {'qwen4-local'}
$env:HF_HUB_OFFLINE='1';$env:TRANSFORMERS_OFFLINE='1';$env:HF_HUB_DISABLE_TELEMETRY='1'
foreach ($port in @(8080,8765)) {if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {throw "Puerto $port ocupado. Cierra la instancia anterior."}}
$processes=@()
# Ephemeral local authentication protects the slot management endpoints.
$env:UGIA_LLM_API_KEY=[Guid]::NewGuid().ToString('N')+[Guid]::NewGuid().ToString('N')
$env:LLAMA_API_KEY=$env:UGIA_LLM_API_KEY
$env:UGIA_KV_DISK='0'; $env:UGIA_KV_FINGERPRINT=''
$env:UGIA_AGENT_CACHE=if ($NoAgentCache) {'0'} else {'1'}
$nativeSpec=@{Off='none';NgramSimple='ngram-simple';NgramMapK='ngram-map-k';MTP='draft-mtp'}[$SpeculativeMode]
$perfArgs=" --spec-type $nativeSpec"
if ($SpeculativeMode -eq 'MTP') {$perfArgs+=" --spec-draft-n-max $DraftTokens"}
if ($SpeculativeMode -ne 'Off') {Write-Warning 'Experimental single-slot text-only decoding. No guarantee of speed or startup. Compare exact outputs; restart without experiment on failure.'}
if ($Threads -gt 0) {$perfArgs+=" --threads $Threads"}
if ($BatchThreads -gt 0) {$perfArgs+=" --threads-batch $BatchThreads"}
if ($BatchSize -gt 0) {$perfArgs+=" --batch-size $BatchSize"}
if ($MicroBatchSize -gt 0) {$perfArgs+=" --ubatch-size $MicroBatchSize"}
$effectiveBatch=if ($BatchSize -gt 0) {$BatchSize} else {2048}
$effectiveMicro=if ($MicroBatchSize -gt 0) {$MicroBatchSize} else {512}
if ($effectiveMicro -gt $effectiveBatch) {throw 'MicroBatchSize cannot exceed BatchSize.'}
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
    function Start-LocalModel($chosen,[int]$count=1) {
        $env:UGIA_MOE_PROFILE=$chosen.Name
        $env:UGIA_MOE_CACHE_MIB=[string]$chosen.CacheMiB
        $env:UGIA_GPU_LAYERS=[string]$chosen.Layers
        $env:UGIA_PARALLEL_SLOTS=[string]$count
        $env:UGIA_CALIBRATION_PROFILE=(@{runtime_tag=$cfg.runtime_tag;runtime=$cfg.runtime;model_hashes=@(@($cfg.shards)+@($cfg.projector)|ForEach-Object {$_.sha256});context=$ctx;slots=$count;moe=$chosen.Name;gpu_layers=$chosen.Layers;expert_cache_mib=$chosen.CacheMiB;expert_cpu_share=if ($chosen.Name -eq 'AdvancedAdaptive') {$chosen.CpuShare} else {'0'};expert_load_mode=if ($chosen.Name -eq 'AdvancedAdaptive') {$chosen.LoadMode} else {'mmap'};kv_type=$cacheType;threads=$Threads;batch_threads=$BatchThreads;batch_size=$BatchSize;microbatch=$MicroBatchSize;ngram=($SpeculativeMode -in @('NgramSimple','NgramMapK'));speculative_mode=$SpeculativeMode;draft_tokens=if ($SpeculativeMode -eq 'MTP') {$DraftTokens} else {0};text_only=[bool]$TextOnly;cpu=$cpuNames;gpu=$gpuNames}|ConvertTo-Json -Compress -Depth 4)
        $effectiveSlotArgs=if ($count -eq 1) {$slotArgs} else {''}
        $env:UGIA_KV_DISK=if ($effectiveSlotArgs) {'1'} else {'0'}
        $env:UGIA_KV_FINGERPRINT=if ($effectiveSlotArgs) {$baseFingerprint+'|'+$chosen.Args} else {''}
        $perSlot=[int][math]::Floor($ctx/$count)
        $parallelArgs=if ($count -gt 1) {" --cont-batching --kv-unified-per-slot $perSlot"} else {''}
        $visionArgs=if ($TextOnly) {''} else {" --mmproj ""$proj"" --no-mmproj-offload"}
        $arguments="-m ""$gguf""$visionArgs --host 127.0.0.1 --port 8080 -c $ctx --alias qwen4-local --jinja --flash-attn auto --parallel $count --cache-ram 0 -ctk $cacheType -ctv $cacheType$effectiveSlotArgs$parallelArgs"+$chosen.Args+$perfArgs
        $suffix=if ($chosen.Name -eq 'Hybrid') {'-hybrid'} elseif ($chosen.Name -eq 'AdvancedAdaptive') {"-advanced-$($chosen.Layers)-$($chosen.CacheMiB)-$($chosen.CpuShare)-$($chosen.LoadMode)"} else {''}
        if ($count -gt 1) {$suffix+='-parallel'}
        if ($TextOnly) {$suffix+='-text-'+$SpeculativeMode}
        Write-Host "Qwen4: perfil $($chosen.Name), contexto total $ctx, slots $count, contexto por slot solicitado $perSlot, capas GPU $($chosen.Layers), cache expertos $($chosen.CacheMiB) MiB (solicitada)."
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
    try {
        $p=Start-LocalModel $profile $slots
    } catch {
        if (Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue) {throw 'El puerto sigue ocupado; no se iniciara un segundo motor.'}
        if ($MoeProfile -eq 'AdvancedAdaptive') {throw 'AdvancedAdaptive startup failed. No silent fallback; close and restart with Hybrid -Context 16384 -GpuLayers 16 -ExpertCacheMiB 1024 -ParallelAgents 1 -NoDiskCache.'}
        if ($SpeculativeMode -ne 'Off') {throw 'Experimental startup failed; inspect logs and restart with the baseline. No silent fallback.'}
        if ($slots -gt 1) {
            Write-Warning 'Arranque paralelo fallido; reintento con un slot.'
            try {$p=Start-LocalModel $profile 1} catch {
                if ($profile.Name -ne 'Hybrid' -or (Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue)) {throw}
                $p=Start-LocalModel $stable 1
            }
        } elseif ($profile.Name -eq 'Hybrid') {
            Write-Warning 'Inicio Hybrid fallido; reintento Stable.'
            $p=Start-LocalModel $stable 1
        } else {throw}
    }
    Write-Host "Slots efectivos solicitados: $env:UGIA_PARALLEL_SLOTS; cache SSD: $env:UGIA_KV_DISK."
    $processes+= $p
    $p=Start-Process -FilePath $cfg.python -ArgumentList ('"'+(Join-Path $root 'app.py')+'"') -WorkingDirectory $root -PassThru
    $processes+= $p; Wait-Ready $p 'http://127.0.0.1:8765/api/status' 30
    Start-Process 'http://127.0.0.1:8765'
    Write-Host 'UGIA Studio en ejecución. Pulsa Intro para cerrar y liberar recursos.'
    [void](Read-Host)
} finally {
    foreach ($p in $processes) {if (-not $p.HasExited) {Stop-Process -Id $p.Id -ErrorAction SilentlyContinue}}
}
