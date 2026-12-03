$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$modelPath = Join-Path $root 'model\Nemotron-3.5-Bolt-E4B-Q4_K_M.gguf'
$modelUrl = 'https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-4GB/resolve/main/Nemotron-3.5-Bolt-E4B-Q4_K_M.gguf?download=true'
$headers = @{ 'User-Agent' = 'Nemotron-Portable-Updater' }
$stage = Join-Path $root '_update-windows'

try {
    New-Item -ItemType Directory -Force -Path $stage, (Split-Path -Parent $modelPath), (Join-Path $root 'runtime') | Out-Null
    Write-Host 'Consultando la version oficial del modelo...'
    $tree = Invoke-RestMethod -Uri 'https://huggingface.co/api/models/nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-4GB/tree/main?recursive=false&expand=true' -Headers $headers
    $remoteModel = $tree | Where-Object { $_.path -eq 'Nemotron-3.5-Bolt-E4B-Q4_K_M.gguf' }
    $expectedHash = [string]$remoteModel.lfs.oid
    if (-not $expectedHash) { throw 'No se pudo obtener el hash oficial del modelo.' }
    $currentHash = if (Test-Path -LiteralPath $modelPath) { (Get-FileHash -LiteralPath $modelPath -Algorithm SHA256).Hash.ToLower() } else { '' }

    if ($currentHash -ne $expectedHash.ToLower()) {
        $temporaryModel = "$modelPath.download"
        Write-Host 'Descargando el modelo oficial actualizado...'
        & curl.exe -L --fail --retry 3 --output $temporaryModel $modelUrl
        if ($LASTEXITCODE -ne 0) { throw 'La descarga del modelo fallo.' }
        $downloadedHash = (Get-FileHash -LiteralPath $temporaryModel -Algorithm SHA256).Hash.ToLower()
        if ($downloadedHash -ne $expectedHash.ToLower()) { throw 'El hash del modelo descargado no coincide.' }
        if (Test-Path -LiteralPath $modelPath) { Move-Item -LiteralPath $modelPath -Destination "$modelPath.previous" -Force }
        Move-Item -LiteralPath $temporaryModel -Destination $modelPath -Force
        Remove-Item -LiteralPath "$modelPath.previous" -Force -ErrorAction SilentlyContinue
    } else {
        Write-Host 'El modelo ya esta actualizado.'
    }

    $docs = Join-Path $root 'docs'
    New-Item -ItemType Directory -Force -Path $docs | Out-Null
    Invoke-WebRequest -Uri 'https://github.com/OpenMDW/OpenMDW/raw/main/1.1/LICENSE.OpenMDW-1.1' -Headers $headers -OutFile (Join-Path $docs 'LICENSE.OpenMDW-1.1.txt')
    Invoke-WebRequest -Uri 'https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-4GB/raw/main/README.md' -Headers $headers -OutFile (Join-Path $docs 'NVIDIA-MODEL-CARD.md')

    Write-Host 'Consultando la version Windows de llama.cpp...'
    $release = (Invoke-RestMethod -Uri 'https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=1' -Headers $headers)[0]
    $tag = [string]$release.tag_name
    $runtime = Join-Path $root 'runtime\windows-x64'
    $versionFile = Join-Path $runtime 'VERSION.txt'
    $currentVersion = if (Test-Path $versionFile) { (Get-Content -LiteralPath $versionFile -Raw).Trim() } else { '' }
    if ($currentVersion -ne $tag) {
        $asset = $release.assets | Where-Object { $_.name -eq "llama-$tag-bin-win-cpu-x64.zip" }
        if (-not $asset) { throw "No existe binario Windows x64 para $tag." }
        $archive = Join-Path $stage 'llama-windows-x64.zip'
        $newRuntime = Join-Path $stage 'windows-x64'
        Invoke-WebRequest -Uri $asset.browser_download_url -Headers $headers -OutFile $archive
        Expand-Archive -LiteralPath $archive -DestinationPath $newRuntime -Force
        if (-not (Test-Path (Join-Path $newRuntime 'llama-server.exe'))) { throw 'Runtime Windows incompleto.' }
        Set-Content -LiteralPath (Join-Path $newRuntime 'VERSION.txt') -Value $tag -NoNewline
        if (Test-Path -LiteralPath $runtime) { Move-Item -LiteralPath $runtime -Destination "$runtime.previous" -Force }
        Move-Item -LiteralPath $newRuntime -Destination $runtime -Force
        Remove-Item -LiteralPath "$runtime.previous" -Recurse -Force -ErrorAction SilentlyContinue
        Write-Host "Runtime Windows actualizado a $tag."
    } else {
        Write-Host 'El runtime Windows ya esta actualizado.'
    }

    if ($env:UGIA_INSTALL_BONSAI -eq '1') {
        Write-Host 'Actualizando Bonsai 2.5 27B y su runtime oficial...'
        & (Join-Path $PSScriptRoot 'actualizar-bonsai-windows.ps1') -Root $root
    } else { Write-Host 'Bonsai es opcional: establece UGIA_INSTALL_BONSAI=1 para instalarlo.' }
} finally {
    Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath "$modelPath.download" -Force -ErrorAction SilentlyContinue
}
