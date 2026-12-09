# Pure profile selection, without touching hardware or launching a process.
function Get-UGIAExpertProfile {
    param(
        [ValidateSet('Auto','Hybrid','Stable','CPU','AdvancedAdaptive')][string]$Requested='Auto',
        [string]$Runtime='cpu',
        [int]$InstalledLayers=0,
        [int]$ExplicitLayers=-1,
        [int]$FreeMiB=0,
        [int]$ExpertCacheMiB=0,
        [int]$TotalMiB=0,
        [double]$FreeRamGiB=0,
        [double]$WeightGiB=0
    )
    $baseline=if ($ExplicitLayers -ge 0) {$ExplicitLayers} else {[math]::Max(0,$InstalledLayers)}
    if ($Requested -eq 'AdvancedAdaptive' -and ($Runtime -ne 'cuda12' -or $ExplicitLayers -eq 0)) {throw 'AdvancedAdaptive requires CUDA12 and positive GPU layers.'}
    if ($Runtime -ne 'cuda12' -or $Requested -eq 'CPU' -or $ExplicitLayers -eq 0) {
        return [pscustomobject]@{Name='CPU';Layers=0;CacheMiB=0;Args=' -ngl 0 --load-mode mmap --lazy-mode auto'}
    }
    if ($Requested -eq 'AdvancedAdaptive') {
        # The first advanced candidate is deliberately incremental, not the
        # fastest assumed profile. Never silently clamp a benchmark candidate.
        if ($TotalMiB -lt 7800 -or $FreeMiB -lt 6500 -or $WeightGiB -le 0 -or $FreeRamGiB -lt ($WeightGiB+12)) {
            throw 'AdvancedAdaptive requires measured startup headroom: CUDA12, >=7800 MiB total VRAM, >=6500 MiB free VRAM and weights plus 12 GiB free RAM.'
        }
        $layers=if ($ExplicitLayers -gt 0) {$ExplicitLayers} else {24}
        $cache=if ($ExpertCacheMiB -gt 0) {$ExpertCacheMiB} else {1024}
        if ($layers -notin @(16,24,32) -or $cache -notin @(1024,2048,3072)) {throw 'Unsupported AdvancedAdaptive calibration candidate.'}
        if ($cache -gt [math]::Min(3072,$FreeMiB-3500)) {throw 'Insufficient startup VRAM headroom for requested expert cache.'}
        return [pscustomobject]@{
            Name='AdvancedAdaptive';Layers=$layers;CacheMiB=$cache
            Args=" -ngl $layers --cpu-moe --moe-cache-mib $cache --moe-cache-cpu-share 0 --load-mode mmap --lazy-mode auto"
        }
    }
    # Stable preserves the original GPU layer allocation. Auto only attempts
    # dynamic caching with enough measured free VRAM on a single NVIDIA GPU.
    if ($Requested -eq 'Stable' -or $FreeMiB -lt 4096 -or ($baseline -eq 0 -and $Requested -ne 'Hybrid')) {
        return [pscustomobject]@{Name='Stable';Layers=$baseline;CacheMiB=0;Args=" -ngl $baseline --load-mode mmap --lazy-mode auto"}
    }
    $layers=if ($ExplicitLayers -gt 0) {$ExplicitLayers} elseif ($FreeMiB -ge 6144) {16} else {8}
    $recommended=if ($FreeMiB -ge 6144) {1024} else {512}
    # Leave headroom for attention weights, active KV, activations and desktop.
    # This is a conservative heuristic, not a proof of sufficient VRAM.
    $limit=[int][math]::Min(2048,[math]::Floor($FreeMiB/4))
    $cache=if ($ExpertCacheMiB -gt 0) {[int][math]::Min($ExpertCacheMiB,$limit)} else {[int][math]::Min($recommended,$limit)}
    return [pscustomobject]@{
        Name='Hybrid';Layers=$layers;CacheMiB=$cache
        Args=" -ngl $layers --cpu-moe --moe-cache-mib $cache --moe-cache-cpu-share 0 --load-mode mmap --lazy-mode auto"
    }
}

function Get-UGIAFreeVram {
    # Never infer free VRAM from the total reported at installation.
    if (-not (Get-Command nvidia-smi -ErrorAction SilentlyContinue)) {return 0}
    try {
        $raw=@(& nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits 2>$null)
        if ($LASTEXITCODE -ne 0 -or $raw.Count -ne 1 -or $raw[0] -notmatch '^\s*(\d+)\s*$') {return 0}
        return [int]$Matches[1]
    } catch {return 0}
}


function Get-UGIAVramSample {
    if (-not (Get-Command nvidia-smi -ErrorAction SilentlyContinue)) {return $null}
    try {
        $raw=@(& nvidia-smi --query-gpu=memory.total,memory.free,memory.used,temperature.gpu --format=csv,noheader,nounits 2>$null)
        if ($LASTEXITCODE -ne 0 -or $raw.Count -ne 1 -or $raw[0] -notmatch '^\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*$') {return $null}
        return [pscustomobject]@{TotalMiB=[int]$Matches[1];FreeMiB=[int]$Matches[2];UsedMiB=[int]$Matches[3];TemperatureC=[int]$Matches[4]}
    } catch {return $null}
}
