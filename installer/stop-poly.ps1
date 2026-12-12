$ErrorActionPreference='Stop'
$app=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$homeRoot=[IO.Path]::GetFullPath((Join-Path $app '..'))
$imageRoot=[IO.Path]::GetFullPath((Join-Path $homeRoot 'ImageGen'))
$manifest=Join-Path $homeRoot 'Data\PolyStrata\studio-test\studio-processes.json'
if(-not(Test-Path -LiteralPath $manifest)){Write-Output 'No Studio session was started by this launcher.';exit 0}
$m=Get-Content -LiteralPath $manifest -Raw|ConvertFrom-Json
$owned=@{}
foreach($id in @($m.engine_pid,$m.studio_pid,$m.image_pid)){if($id){$owned[[int]$id]=$true}}
$all=@(Get-CimInstance Win32_Process)
$q=[Collections.Generic.Queue[int]]::new()
foreach($id in $owned.Keys){$q.Enqueue([int]$id)}
while($q.Count){$parent=$q.Dequeue();foreach($child in $all|Where-Object {$_.ParentProcessId -eq $parent}){if($child.ExecutablePath -and ($child.ExecutablePath.StartsWith($app,[StringComparison]::OrdinalIgnoreCase) -or $child.ExecutablePath.StartsWith($imageRoot,[StringComparison]::OrdinalIgnoreCase))){if(-not $owned.ContainsKey([int]$child.ProcessId)){$owned[[int]$child.ProcessId]=$true;$q.Enqueue([int]$child.ProcessId)}}}}
foreach($id in @($owned.Keys|Sort-Object -Descending)){if(Get-Process -Id ([int]$id) -ErrorAction SilentlyContinue){Stop-Process -Id ([int]$id) -Force -ErrorAction SilentlyContinue}}
Remove-Item -LiteralPath $manifest -Force
Write-Output 'UG.IA Studio and PolyStrata stopped.'
