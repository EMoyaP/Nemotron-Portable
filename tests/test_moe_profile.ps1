$ErrorActionPreference='Stop'
. (Join-Path (Split-Path -Parent $PSScriptRoot) 'installer/moe-profile.ps1')
function Assert-Equal($actual,$expected,[string]$label) {
    if ($actual -ne $expected) {throw "$label expected $expected got $actual"}
}
$p=Get-UGIAExpertProfile -Runtime cuda12 -InstalledLayers 5 -FreeMiB 7000
Assert-Equal $p.Name Hybrid '8 GB target, adequate free VRAM'
Assert-Equal $p.CacheMiB 1024 'conservative cache'
Assert-Equal $p.Layers 16 'hybrid layer allocation'
if ($p.Args -notmatch '--cpu-moe --moe-cache-mib 1024') {throw 'Expert offload flags missing'}
if ($p.Args -notmatch '--load-mode mmap --lazy-mode auto') {throw 'mmap flags missing'}
$p=Get-UGIAExpertProfile -Runtime cuda12 -InstalledLayers 5 -FreeMiB 4500
Assert-Equal $p.CacheMiB 512 'lower VRAM budget'
Assert-Equal $p.Layers 8 'lower VRAM layers'
$p=Get-UGIAExpertProfile -Runtime cuda12 -InstalledLayers 5 -FreeMiB 1000
Assert-Equal $p.Name Stable 'insufficient free VRAM'
Assert-Equal $p.Layers 5 'fallback preserves allocation'
$p=Get-UGIAExpertProfile -Runtime cuda12 -InstalledLayers 5 -FreeMiB 8000 -Requested Stable
Assert-Equal $p.CacheMiB 0 'stable disables expert cache'
$p=Get-UGIAExpertProfile -Runtime cpu -InstalledLayers 5 -FreeMiB 8000
Assert-Equal $p.Name CPU 'CPU binary'
Assert-Equal $p.Layers 0 'no GPU'
$p=Get-UGIAExpertProfile -Runtime cuda12 -InstalledLayers 5 -ExplicitLayers 0 -FreeMiB 8000
Assert-Equal $p.Name CPU 'explicit CPU'
$p=Get-UGIAExpertProfile -Runtime cuda12 -InstalledLayers 5 -Requested CPU -FreeMiB 8000
Assert-Equal $p.Name CPU 'CPU profile'
$p=Get-UGIAExpertProfile -Runtime cuda12 -InstalledLayers 5 -ExplicitLayers 3 -FreeMiB 7000 -ExpertCacheMiB 2048
Assert-Equal $p.Layers 3 'explicit positive layer count'
Assert-Equal $p.CacheMiB 1750 'bounded requested cache'
$p=Get-UGIAExpertProfile -Runtime cuda12 -InstalledLayers 0 -FreeMiB 8000
Assert-Equal $p.Name Stable 'preserve disabled GPU in auto'
$p=Get-UGIAExpertProfile -Runtime cuda12 -InstalledLayers 0 -Requested Hybrid -FreeMiB 8000
Assert-Equal $p.Name Hybrid 'explicit hybrid with capable GPU'
Write-Host 'MoE profile selection assertions passed.'

$p=Get-UGIAExpertProfile -Runtime cuda12 -Requested AdvancedAdaptive -InstalledLayers 16 -FreeMiB 7400 -TotalMiB 8151 -FreeRamGiB 48 -WeightGiB 22
Assert-Equal $p.Name AdvancedAdaptive 'explicit experimental profile'
Assert-Equal $p.Layers 24 'incremental first candidate'
Assert-Equal $p.CacheMiB 1024 'unchanged baseline cache'
$p=Get-UGIAExpertProfile -Runtime cuda12 -Requested AdvancedAdaptive -ExplicitLayers 16 -ExpertCacheMiB 3072 -FreeMiB 7200 -TotalMiB 8151 -FreeRamGiB 48 -WeightGiB 22
Assert-Equal $p.CacheMiB 3072 'explicit larger cache is not silently clamped'
foreach ($case in @(
    @{Runtime='cpu';TotalMiB=8151;FreeMiB=7200;FreeRamGiB=48;WeightGiB=22},
    @{Runtime='cuda12';TotalMiB=8151;FreeMiB=6200;FreeRamGiB=48;WeightGiB=22},
    @{Runtime='cuda12';TotalMiB=8151;FreeMiB=7200;FreeRamGiB=30;WeightGiB=22}
)) {
    $rejected=$false
    try {Get-UGIAExpertProfile -Requested AdvancedAdaptive -InstalledLayers 16 @case | Out-Null} catch {$rejected=$true}
    if (-not $rejected) {throw 'Unsafe advanced candidate accepted'}
}
Write-Host 'AdvancedAdaptive profile assertions passed.'

$p=Get-UGIAExpertProfile -Runtime cuda12 -Requested AdvancedAdaptive -ExplicitLayers 16 -ExpertCacheMiB 1536 -ExpertCpuShare 0.95 -ExpertLoadMode none -FreeMiB 7200 -TotalMiB 8151 -FreeRamGiB 48 -WeightGiB 22
Assert-Equal $p.CpuShare '0.95' 'calibrated CPU miss share'
Assert-Equal $p.LoadMode none 'calibrated load mode'
if ($p.Args -notmatch '--moe-cache-mib 1536 --moe-cache-cpu-share 0\.95 --load-mode none') {throw 'Calibrated MoE arguments missing'}
