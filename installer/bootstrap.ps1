param([string]$Root=(Split-Path -Parent $PSScriptRoot),[switch]$RefreshModel)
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
    if ($drive.AvailableFreeSpace -lt 5GB) {throw 'Espacio insuficiente para actualizar el entorno.'}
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
        $directory=($Name -replace '/[^/]+$','')
        $treePath=if ($Name.Contains('/')) {"/$directory"} else {''}
        $items=Invoke-RestMethod -Uri "https://huggingface.co/api/models/$Repository/tree/$($rev)$($treePath)?recursive=false&expand=true" -Headers $headers
        $entry=@($items|Where-Object {$_.path -eq $Name})
        if ($entry.Count -ne 1 -or -not $entry[0].lfs.oid) {throw "GGUF no encontrado con hash: $Name"}
        Write-Host "Instalando $Alias ($([math]::Round($entry[0].size/1GB,1)) GiB)"
        $destination=Join-Path $models $Name
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $destination) | Out-Null
        $expected=[string]$entry[0].lfs.oid
        if ((Test-Path -LiteralPath $destination) -and ((Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash -eq $expected)) {
            Write-Host "Archivo verificado: $Name"
        } else {
            $remaining=[int64]$entry[0].size
            $partial="$destination.partial"
            if (Test-Path -LiteralPath $partial) {$remaining=[math]::Max(0,$remaining-(Get-Item -LiteralPath $partial).Length)}
            $free=([IO.DriveInfo]::new([IO.Path]::GetPathRoot($Root))).AvailableFreeSpace
            if ($free -lt ($remaining+5GB)) {throw "Espacio insuficiente para $Name. No se borrarán los modelos anteriores."}
            Download "https://huggingface.co/$Repository/resolve/$rev/$Name" $destination $expected
        }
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
    $tag='b12973'; $release="https://github.com/ggml-org/llama.cpp/releases/download/$tag"
    $kind=if ($vram -ge 4096 -and $cuda -ge 1204) {'cuda12'} else {'cpu'}
    $packs=@(@{name="llama-$tag-bin-win-cpu-x64.zip";hash='617e10f8d9ad0029660fa2507c330e2141f98fb29c8712af6f4e4af7a2b3785f'})
    if ($kind -eq 'cuda12') {
        $packs=@(
            @{name="llama-$tag-bin-win-cuda-12.4-x64.zip";hash='a66111df88e53aef4cfb17309be34b5f368b8a072168efbf8764b49a7dff7aa2'},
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
    $repository='unsloth/Qwen4-35B-A3B-GGUF'
    # Repairs preserve the installed revision rather than silently following a moving HF branch.
    $installedRevision=''
    $configPath=Join-Path $Root 'studio-config.json'
    if ((Test-Path -LiteralPath $configPath) -and -not $RefreshModel) {
        try {
            $old=Get-Content -LiteralPath $configPath -Raw|ConvertFrom-Json
            $oldShards=@($old.shards)+@($old.projector)
            if ($old.schema -eq 2 -and $oldShards.Count -eq 3 -and @($oldShards|Where-Object {$_.repo -eq $repository -and $_.revision -match '^[a-f0-9]{40}
    $second=Install-Model $repository 'UD-Q4_K_M/Qwen4-35B-A3B-UD-Q4_K_M-00002-of-00002.gguf' 'qwen4-shard2' $first.revision
    $projector=Install-Model $repository 'mmproj-BF16.gguf' 'qwen4-projector' $first.revision
    $layers=if ($kind -eq 'cuda12') {[math]::Min(6,[math]::Max(1,[math]::Floor($vram/1536)))} else {0}
    $ctx=if ($ram -ge 60) {32768} else {8192}
    $cfg=@{schema=2;server=$server.FullName;python=$py;context=$ctx;gpu_layers=$layers;models=@($first);shards=@($first,$second);projector=$projector;ram_gib=$ram;vram_mib=$vram;runtime=$kind;runtime_tag=$tag}
    Push-Location $Root
    try {
        & $py -m pip --isolated check
        if ($LASTEXITCODE -ne 0) {throw 'Dependencias Python incompatibles.'}
        & $py -m unittest discover -s tests -v
        if ($LASTEXITCODE -ne 0) {throw 'Pruebas unitarias fallidas.'}
    } finally {Pop-Location}
    $tmp=Join-Path $Root 'studio-config.json.tmp'
    $cfg|ConvertTo-Json -Depth 6|Set-Content -LiteralPath $tmp -Encoding UTF8
    Move-Item -LiteralPath $tmp -Destination (Join-Path $Root 'studio-config.json') -Force
    Write-Host 'Perfil de conversación, documentos y visión instalado. Validación de inferencia al iniciar.'
} finally {Stop-Transcript}
}).Count -eq 3) {
                $revisions=@($oldShards|ForEach-Object {$_.revision}|Sort-Object -Unique)
                if ($revisions.Count -eq 1) {$installedRevision=$revisions[0]}
            }
        } catch {throw 'No se pudo leer la configuración anterior. Conserva una copia y revisa la instalación antes de reparar.'}
        if ($old.schema -eq 2 -and -not $installedRevision) {throw 'No se pudo determinar una revisión coherente de los pesos. Revisa la configuración; usa -RefreshModel solo si autorizas actualizar el modelo.'}
    }
    if ($installedRevision) {Write-Host "Reparación con revisión instalada $installedRevision"}
    $first=Install-Model $repository 'UD-Q4_K_M/Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf' 'qwen4' $installedRevision
    $second=Install-Model $repository 'UD-Q4_K_M/Qwen4-35B-A3B-UD-Q4_K_M-00002-of-00002.gguf' 'qwen4-shard2' $first.revision
    $projector=Install-Model $repository 'mmproj-BF16.gguf' 'qwen4-projector' $first.revision
    $layers=if ($kind -eq 'cuda12') {[math]::Min(6,[math]::Max(1,[math]::Floor($vram/1536)))} else {0}
    $ctx=if ($ram -ge 60) {32768} else {8192}
    $cfg=@{schema=2;server=$server.FullName;python=$py;context=$ctx;gpu_layers=$layers;models=@($first);shards=@($first,$second);projector=$projector;ram_gib=$ram;vram_mib=$vram;runtime=$kind;runtime_tag=$tag}
    & $py -m unittest discover -s (Join-Path $Root 'tests') -v
    if ($LASTEXITCODE -ne 0) {throw 'Pruebas unitarias fallidas.'}
    $tmp=Join-Path $Root 'studio-config.json.tmp'
    $cfg|ConvertTo-Json -Depth 6|Set-Content -LiteralPath $tmp -Encoding UTF8
    Move-Item -LiteralPath $tmp -Destination (Join-Path $Root 'studio-config.json') -Force
    Write-Host 'Perfil de conversación, documentos y visión instalado. Validación de inferencia al iniciar.'
} finally {Stop-Transcript}
