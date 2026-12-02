param(
    [Parameter(Mandatory = $true)]
    [string]$Root
)

$ErrorActionPreference = 'Stop'
$headers = @{ 'User-Agent' = 'Nemotron-Portable-Updater' }
$stage = Join-Path $Root '_update-bonsai-windows'
$modelRoot = Join-Path $Root 'bonsai\model'
$runtime = Join-Path $Root 'bonsai\runtime\windows-x64'

function Get-RemoteLfsFile([string]$Repository, [string]$FileName) {
    $tree = Invoke-RestMethod -Uri "https://huggingface.co/api/models/$Repository/tree/main?recursive=false&expand=true" -Headers $headers
    $item = $tree | Where-Object { $_.path -eq $FileName }
    if (-not $item -or -not $item.lfs.oid) { throw "No se pudo obtener el hash oficial de $FileName." }
    return $item
}

function Update-HuggingFaceFile([string]$Repository, [string]$FileName, [string]$Destination) {
    $remote = Get-RemoteLfsFile $Repository $FileName
    $expectedHash = [string]$remote.lfs.oid
    $currentHash = if (Test-Path -LiteralPath $Destination) { (Get-FileHash -LiteralPath $Destination -Algorithm SHA256).Hash.ToLowerInvariant() } else { '' }
    if ($currentHash -eq $expectedHash.ToLowerInvariant()) {
        Write-Host "Bonsai: $FileName ya esta actualizado."
        return
    }
    $temporary = "$Destination.download"
    Write-Host "Descargando Bonsai: $FileName ..."
    & curl.exe -L --fail --retry 3 --continue-at - --output $temporary "https://huggingface.co/$Repository/resolve/main/$FileName"
    if ($LASTEXITCODE -ne 0) { throw "La descarga de $FileName fallo." }
    $downloadedHash = (Get-FileHash -LiteralPath $temporary -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($downloadedHash -ne $expectedHash.ToLowerInvariant()) { throw "El hash de $FileName no coincide con el publicado por PrismML." }
    if (Test-Path -LiteralPath $Destination) { Move-Item -LiteralPath $Destination -Destination "$Destination.previous" -Force }
    Move-Item -LiteralPath $temporary -Destination $Destination -Force
    Remove-Item -LiteralPath "$Destination.previous" -Force -ErrorAction SilentlyContinue
}

try {
    New-Item -ItemType Directory -Force -Path $stage, $modelRoot | Out-Null
    $repo = 'prism-ml/Ternary-Bonsai-2.5-27B-GGUF'
    Update-HuggingFaceFile $repo 'Ternary-Bonsai-2.5-27B-PQ2_0-mtp.gguf' (Join-Path $modelRoot 'Ternary-Bonsai-2.5-27B-PQ2_0-mtp.gguf')
    Update-HuggingFaceFile $repo 'Ternary-Bonsai-2.5-27B-mmproj-Q8_0.gguf' (Join-Path $modelRoot 'Ternary-Bonsai-2.5-27B-mmproj-Q8_0.gguf')
    Invoke-WebRequest -Uri "https://huggingface.co/$repo/raw/main/README.md" -Headers $headers -OutFile (Join-Path $Root 'docs\BONSAI-2.5-MODEL-CARD.md')
    Invoke-WebRequest -Uri "https://huggingface.co/$repo/raw/main/LICENSE" -Headers $headers -OutFile (Join-Path $Root 'docs\LICENSE.BONSAI-2.5.Apache-2.0.txt')

    Write-Host 'Consultando el runtime oficial PrismML para Windows...'
    $release = Invoke-RestMethod -Uri 'https://api.github.com/repos/PrismML-Eng/llama.cpp/releases/latest' -Headers $headers
    $tag = [string]$release.tag_name
    $versionFile = Join-Path $runtime 'VERSION.txt'
    $currentVersion = if (Test-Path -LiteralPath $versionFile) { (Get-Content -LiteralPath $versionFile -Raw).Trim() } else { '' }
    if ($currentVersion -ne $tag) {
        $asset = $release.assets | Where-Object { $_.name -eq "llama-$tag-bin-win-cpu-x64.zip" }
        if (-not $asset) { throw "No existe binario CPU Windows x64 para $tag." }
        $archive = Join-Path $stage 'prism-windows-x64.zip'
        $newRuntime = Join-Path $stage 'windows-x64'
        Invoke-WebRequest -Uri $asset.browser_download_url -Headers $headers -OutFile $archive
        Expand-Archive -LiteralPath $archive -DestinationPath $newRuntime -Force
        if (-not (Test-Path (Join-Path $newRuntime 'llama-server.exe'))) { throw 'El runtime PrismML descargado está incompleto.' }
        Set-Content -LiteralPath (Join-Path $newRuntime 'VERSION.txt') -Value $tag -NoNewline
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $runtime) | Out-Null
        if (Test-Path -LiteralPath $runtime) { Move-Item -LiteralPath $runtime -Destination "$runtime.previous" -Force }
        Move-Item -LiteralPath $newRuntime -Destination $runtime -Force
        Remove-Item -LiteralPath "$runtime.previous" -Recurse -Force -ErrorAction SilentlyContinue
        Write-Host "Runtime PrismML actualizado a $tag."
    } else {
        Write-Host 'El runtime PrismML ya esta actualizado.'
    }
} finally {
    Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue
    Get-ChildItem -LiteralPath $modelRoot -Filter '*.download' -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue
}
