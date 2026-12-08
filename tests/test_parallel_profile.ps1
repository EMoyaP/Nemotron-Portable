$ErrorActionPreference='Stop'
. (Join-Path (Split-Path -Parent $PSScriptRoot) 'installer/parallel-profile.ps1')
if ((Get-UGIAParallelSlots -Context 32768 -TotalRamGiB 64 -FreeRamGiB 50 -WeightGiB 35) -ne 2) {throw 'Expected two slots'}
if ((Get-UGIAParallelSlots -Context 32768 -TotalRamGiB 64 -FreeRamGiB 40 -WeightGiB 35) -ne 1) {throw 'RAM headroom'}
if ((Get-UGIAParallelSlots -Context 32768 -TotalRamGiB 32 -FreeRamGiB 29 -WeightGiB 14) -ne 1) {throw 'Low RAM'}
if ((Get-UGIAParallelSlots -Requested 1 -Context 32768 -TotalRamGiB 64 -FreeRamGiB 50 -WeightGiB 35) -ne 1) {throw 'Explicit serial'}
if ((Get-UGIAParallelSlots -Requested 2 -Context 8192 -TotalRamGiB 64 -FreeRamGiB 50 -WeightGiB 35) -ne 1) {throw 'Minimum slot context'}
if ((Get-UGIAParallelSlots -Requested 2 -Context 16384 -TotalRamGiB 64 -FreeRamGiB 50 -WeightGiB 35) -ne 2) {throw 'Explicit 2, sufficient context'}
Write-Host 'Parallel profile assertions passed.'
