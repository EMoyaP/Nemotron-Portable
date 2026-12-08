# Decide slot count before model load, without duplicating weights.
function Get-UGIAParallelSlots {
    param([ValidateRange(0,2)][int]$Requested=0,[int]$Context=32768,
          [double]$TotalRamGiB=0,[double]$FreeRamGiB=0,[double]$WeightGiB=0)
    if ($Requested -eq 1 -or $Context -lt 16384) {return 1}
    if ($TotalRamGiB -lt 60 -or $WeightGiB -le 0 -or $FreeRamGiB -lt ($WeightGiB+12)) {return 1}
    if ($Requested -eq 2 -or $Context -ge 32768) {return 2}
    return 1
}
