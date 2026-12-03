param([string]$Root=(Split-Path -Parent $PSScriptRoot),[switch]$SkipClover)
$ErrorActionPreference='Stop'
$Root=[IO.Path]::GetFullPath($Root)
if ($env:PROCESSOR_ARCHITECTURE -ne 'AMD64') {throw 'Se requiere Windows x64.'}
[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12
$headers=@{'User-Agent'='UGIA-Studio-Setup'}
$cache=Join-Path $Root 'downloads'; $models=Join-Path $Root 'models'; $runtime=Join-Path $Root 'runtime'; $data=Join-Path $Root 'data'
New-Item -ItemType Directory -Force -Path $cache,$models,$runtime,$data | Out-Null
Start-Transcript -Path (Join-Path $data 'setup.log') -Append
try {
    $ram=[math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB,1)
    if ($ram -lt 32) {throw 'Se requieren 32 GB RAM; se recomiendan 64 GB.'}
    $drive=[IO.DriveInfo]::new([IO.Path]::GetPathRoot($Root))
    $min=if ($SkipClover) {38GB} else {65GB}
    if ($drive.AvailableFreeSpace -lt $min -and -not (Test-Path (Join-Path $Root 'studio-config.json'))) {throw 'Espacio insuficiente.'}
    $vram=0; $cuda=0
    if (Get-Command nvidia-smi -ErrorAction SilentlyContinue) {
        $raw=& nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits 2>$null
        if ($LASTEXITCODE -eq 0) {
            $values=@($raw | ForEach-Object {if ($_ -match '^\s*(\d+)\s*$') {[int]$Matches[1]}})
            if ($values.Count) {$vram=($values|Measure-Object -Maximum).Maximum}
            $info=(& nvidia-smi 2>$null|Out-String)
            if ($info -match 'CUDA Version:\s*(\d+)\.(\d+)') {$cuda=[int]$Matches[1]*100+[int]$Matches[2]}
        }
    }
    Write-Host "RAM $ram GiB; VRAM NVIDIA $vram MiB; CUDA driver $cuda"
    function Download([string]$Url,[string]$Path,[string]$Hash) {
        if ($Hash -notmatch '^[a-fA-F0-9]{64}$') {throw "SHA256 no disponible: $Url"}
        if ((Test-Path -LiteralPath $Path) -and (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash -eq $Hash) {return}
        $part="$Path.partial"
        & curl.exe --proto '=https' --proto-redir '=https' -fL --retry 3 --continue-at - --output $part $Url
        if ($LASTEXITCODE -ne 0) {throw "Descarga interrumpida: $Url"}
        if ((Get-FileHash -LiteralPath $part -Algorithm SHA256).Hash -ne $Hash) {
            Remove-Item -LiteralPath $part -Force
            throw "Hash incorrecto: $Url"
        }
        Move-Item -LiteralPath $part -Destination $Path -Force
    }
    function Install-Model([string]$Repository,[string]$Name,[string]$Alias,[string]$Revision='') {
        $meta=Invoke-RestMethod -Uri "https://huggingface.co/api/models/$Repository" -Headers $headers
        $rev=if ($Revision) {$Revision} else {[string]$meta.sha}
        if ($rev -notmatch '^[a-f0-9]{40}$') {throw "Revisión inválida: $Repository"}
        $items=Invoke-RestMethod -Uri "https://huggingface.co/api/models/$Repository/tree/$($rev)?recursive=false&expand=true" -Headers $headers
        $entry=@($items|Where-Object {$_.path -eq $Name})
        if ($entry.Count -ne 1 -or -not $entry[0].lfs.oid) {throw "GGUF no encontrado con hash: $Name"}
        Write-Host "Instalando $Alias ($([math]::Round($entry[0].size/1GB,1)) GiB)"
        Download "https://huggingface.co/$Repository/resolve/$rev/$Name" (Join-Path $models $Name) ([string]$entry[0].lfs.oid)
        return @{id=$Alias;file=$Name;repo=$Repository;revision=$rev;sha256=[string]$entry[0].lfs.oid;license=[string]$meta.cardData.license}
    }
    $pyRoot=Join-Path $runtime 'python'; $py=Join-Path $pyRoot 'python.exe'
    if (-not (Test-Path -LiteralPath $py)) {
        $exe=Join-Path $cache 'python-3.13.17-amd64.exe'
        & curl.exe --proto '=https' --proto-redir '=https' -fL --retry 3 --output $exe 'https://www.python.org/ftp/python/3.13.17/python-3.13.17-amd64.exe'
        if ($LASTEXITCODE -ne 0) {throw 'Descarga Python fallida.'}
        $sig=Get-AuthenticodeSignature -FilePath $exe
        if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Python Software Foundation') {throw 'Firma de Python no válida.'}
        $args="/quiet InstallAllUsers=0 TargetDir=""$pyRoot"" PrependPath=0 Include_launcher=0 Include_test=0 Include_doc=0 Include_pip=1 Shortcuts=0"
        $p=Start-Process -FilePath $exe -ArgumentList $args -Wait -PassThru
        if ($p.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $py)) {throw 'Instalación Python fallida.'}
    }
    & $py -m pip --isolated install --disable-pip-version-check --no-deps --only-binary=:all: --require-hashes -r (Join-Path $Root 'installer\requirements.txt')
    if ($LASTEXITCODE -ne 0) {throw 'Instalación pypdf fallida.'}
    $tag='b12921'; $release="https://github.com/ggml-org/llama.cpp/releases/download/$tag"
    $kind=if ($vram -ge 4096 -and $cuda -ge 1204) {'cuda12'} else {'cpu'}
    $packs=@(@{name="llama-$tag-bin-win-cpu-x64.zip";hash='808655544475b6902463826516d6a7095e1c6f5cf10f13407dc73396006a5687'})
    if ($kind -eq 'cuda12') {
        $packs=@(
            @{name="llama-$tag-bin-win-cuda-12.4-x64.zip";hash='add56ee19675cf7622dfcbe246a8ce2fbb25f8c3a09794f13c07a1eb67af670a'},
            @{name='cudart-llama-bin-win-cuda-12.4-x64.zip';hash='8c79a9b226de4b3cacfd1f83d24f962d0773be79f1e7b75c6af4ded7e32ae1d6'})
    }
    $llamaDir=Join-Path $runtime "llama-$tag-$kind"
    New-Item -ItemType Directory -Force -Path $llamaDir | Out-Null
    foreach ($pack in $packs) {
        $zip=Join-Path $cache $pack.name
        Download "$release/$($pack.name)" $zip $pack.hash
        Expand-Archive -LiteralPath $zip -DestinationPath $llamaDir -Force
    }
    $server=Get-ChildItem -LiteralPath $llamaDir -Filter 'llama-server.exe' -Recurse|Select-Object -First 1
    if (-not $server) {throw 'llama-server.exe no encontrado.'}
    & $server.FullName --version
    if ($LASTEXITCODE -ne 0) {throw 'El runtime no arranca. Revisa drivers y Visual C++.'}
    $catalog=@()
    $catalog+=Install-Model 'bartowski/Nanbeige_Nanbeige4.3-33B-GGUF' 'Nanbeige_Nanbeige4.3-33B-Q4_K_M.gguf' 'nanbeige'
    if (-not $SkipClover) {$catalog+=Install-Model 'Diffuspace/Clover-35B-A3B-Preview-GGUF' 'Clover-35B-A3B-Preview-Q4_K_M.gguf' 'clover'}
    $vision=Install-Model 'Qwen/Qwen3-VL-4B-Instruct-GGUF' 'Qwen3VL-4B-Instruct-Q4_K_M.gguf' 'vision'
    $projector=Install-Model 'Qwen/Qwen3-VL-4B-Instruct-GGUF' 'mmproj-Qwen3VL-4B-Instruct-F16.gguf' 'projector' $vision.revision
    $layers=if ($kind -eq 'cuda12') {[math]::Min(10,[math]::Max(1,[math]::Floor($vram/1024)))} else {0}
    $cfg=@{server=$server.FullName;python=$py;context=8192;gpu_layers=$layers;models=$catalog;vision=$vision;projector=$projector;ram_gib=$ram;vram_mib=$vram;runtime=$kind;runtime_tag=$tag}
    & $py -m unittest discover -s (Join-Path $Root 'tests') -v
    if ($LASTEXITCODE -ne 0) {throw 'Pruebas unitarias fallidas.'}
    $tmp=Join-Path $Root 'studio-config.json.tmp'
    $cfg|ConvertTo-Json -Depth 6|Set-Content -LiteralPath $tmp -Encoding UTF8
    Move-Item -LiteralPath $tmp -Destination (Join-Path $Root 'studio-config.json') -Force
    Write-Host 'Perfil de conversación, documentos y visión instalado. Validación de inferencia al iniciar.'
} finally {Stop-Transcript}
