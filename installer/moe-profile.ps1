# Pure profile selection, without touching hardware or launching a process.
function Get-UGIAExpertProfile {
    param(
        [ValidateSet('Auto','Hybrid','Stable','CPU')][string]$Requested='Auto',
        [string]$Runtime='cpu',
        [int]$InstalledLayers=0,
        [int]$ExplicitLayers=-1,
        [int]$FreeMiB=0,
        [int]$ExpertCacheMiB=0
    )
    $baseline=if ($ExplicitLayers -ge 0) {$ExplicitLayers} else {[math]::Max(0,$InstalledLayers)}
    if ($Runtime -ne 'cuda12' -or $Requested -eq 'CPU' -or $ExplicitLayers -eq 0) {
        return [pscustomobject]@{Name='CPU';Layers=0;CacheMiB=0;Args=' -ngl 0 --load-mode mmap --lazy-mode auto'}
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
