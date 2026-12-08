param([switch]$CheckHashes,[string]$Root=(Split-Path -Parent $PSScriptRoot))
$ErrorActionPreference='Stop'
$Root=[IO.Path]::GetFullPath($Root)
$problems=@()
$ram=[math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB,1)
$free=[math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB,1)
$disk=[math]::Round(([IO.DriveInfo]::new([IO.Path]::GetPathRoot($Root))).AvailableFreeSpace/1GB,1)
Write-Host "Windows: RAM instalada $ram GiB; RAM libre $free GiB; disco libre $disk GiB."
if ($ram -lt 32) {$problems+='RAM inferior al mínimo del instalador.'}
if ($ram -lt 60) {Write-Warning 'Se recomienda 64 GB RAM; el modelo puede paginar. No garantiza inferencia.'}
if ($disk -lt 8) {Write-Warning 'Menos de 8 GiB libres; la cache SSD puede omitir escrituras.'}
if (Get-Command nvidia-smi -ErrorAction SilentlyContinue) {
    & nvidia-smi --query-gpu=name,memory.total,memory.free,driver_version --format=csv
}
$path=Join-Path $Root 'studio-config.json'
if (-not (Test-Path -LiteralPath $path)) {throw 'No existe studio-config.json. Diagnóstico de hardware anterior; falta instalar.'}
$cfg=Get-Content -LiteralPath $path -Raw|ConvertFrom-Json
if ($cfg.schema -ne 2 -or $cfg.runtime_tag -ne 'b12973') {$problems+='Configuración incompatible.'}
foreach ($exe in @($cfg.python,$cfg.server)) {
    if (-not $exe -or -not (Test-Path -LiteralPath $exe -PathType Leaf)) {$problems+='Falta un ejecutable del runtime.'}
}
$models=Join-Path $Root 'models'
$entries=@($cfg.shards)+@($cfg.projector)
if ($entries.Count -ne 3) {$problems+='Se esperan dos fragmentos y un proyector.'}
$revs=@($entries|ForEach-Object {$_.revision}|Sort-Object -Unique)
if ($revs.Count -ne 1 -or $revs[0] -notmatch '^[a-f0-9]{40}$') {$problems+='Revisiones incoherentes.'}
foreach ($f in $entries) {
    if (-not $f.file -or $f.sha256 -notmatch '^[a-fA-F0-9]{64}$') {$problems+='Metadatos de modelo inválidos.';continue}
    $p=[IO.Path]::GetFullPath((Join-Path $models $f.file))
    if (-not $p.StartsWith($models+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)) {$problems+='Ruta de modelo externa.';continue}
    if (-not (Test-Path -LiteralPath $p -PathType Leaf)) {$problems+="Falta $($f.file)";continue}
    $size=[math]::Round((Get-Item -LiteralPath $p).Length/1GB,2)
    Write-Host "$($f.file): $size GiB"
    if ($CheckHashes -and (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash -ne $f.sha256) {$problems+="SHA256 incorrecto: $($f.file)"}
}
if ($cfg.python -and (Test-Path -LiteralPath $cfg.python -PathType Leaf)) {
    & $cfg.python -c "import sys,importlib.metadata as m; print(sys.version); print('pypdf',m.version('pypdf')); assert m.version('pypdf')=='7.2.0'"
    if ($LASTEXITCODE -ne 0) {$problems+='Python o pypdf no coincide con los requisitos.'}
    & $cfg.python -m pip --isolated check
    if ($LASTEXITCODE -ne 0) {$problems+='pip check detectó incompatibilidades.'}
}
Write-Host "Contexto configurado $($cfg.context); runtime $($cfg.runtime); capas GPU iniciales $($cfg.gpu_layers)."
if ($problems.Count) {$problems|ForEach-Object {Write-Warning $_};exit 1}
Write-Host 'Comprobaciones locales superadas. No se ha cargado el modelo ni probado Docker, web o rendimiento.'
if (-not $CheckHashes) {Write-Host 'Usa -CheckHashes para verificar íntegramente los pesos sin conexión (lectura intensiva del SSD).'}
