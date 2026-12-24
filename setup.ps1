# Run from the source package on Windows x64, using Python 3.12.
param([switch]$WithModel, [switch]$LightOnly)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Get-VerifiedFile([string]$Uri,[string]$Target,[string]$Hash) {
    if ((Test-Path -LiteralPath $Target) -and (Get-FileHash -LiteralPath $Target).Hash -eq $Hash) { return }
    if (Test-Path -LiteralPath $Target) {throw "Unexpected existing file: $Target"}
    curl.exe -fLsS --retry 2 $Uri -o "$Target.partial"
    if ($LASTEXITCODE -ne 0 -or (Get-FileHash -LiteralPath "$Target.partial").Hash -ne $Hash) {
        throw "Download incomplete or hash mismatch: $Target"
    }
    Rename-Item -LiteralPath "$Target.partial" -NewName (Split-Path $Target -Leaf)
}
if (!(Test-Path .venv\Scripts\python.exe)) {
    $userPython=Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'
    if (Test-Path -LiteralPath $userPython) {
        & $userPython -m venv .venv
    } else {
        py -3.12 -m venv .venv
    }
    if ($LASTEXITCODE -ne 0) {throw "Install Python 3.12 including py launcher"}
}
& .\.venv\Scripts\python.exe -m pip install -r requirements.lock
if ($LASTEXITCODE -ne 0) {throw 'Dependencies failed'}
if ($WithModel) {
    New-Item -ItemType Directory -Force runtime | Out-Null
    Get-VerifiedFile 'https://huggingface.co/Xenova/multilingual-e5-small/resolve/main/onnx/model_quantized.onnx' 'runtime\search.onnx' 'f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193'
    Get-VerifiedFile 'https://huggingface.co/Xenova/multilingual-e5-small/resolve/main/tokenizer.json' 'runtime\tokenizer.json' '0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39'
    Get-VerifiedFile 'https://github.com/ggml-org/llama.cpp/releases/download/b13506/llama-b13506-bin-win-vulkan-x64.zip' 'runtime\engine.zip' 'bea3e8f21d9fcfcd86c69af64eb16be64cf8ca56fe88303111792e963eea574c'
    if (!(Test-Path runtime\engine\llama-server.exe)) {
        Expand-Archive -LiteralPath runtime\engine.zip -DestinationPath runtime\engine
    }
    Get-VerifiedFile 'https://huggingface.co/unsloth/Qwen3-1.7B-GGUF/resolve/main/Qwen3-1.7B-Q4_K_M.gguf' 'runtime\model.gguf' 'b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897'
    if (!$LightOnly) {
        Get-VerifiedFile 'https://huggingface.co/unsloth/Qwen3.5-4B-GGUF/resolve/main/Qwen3.5-4B-Q4_K_M.gguf' 'runtime\Qwen3.5-4B.gguf' '00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4'
    }
}
Write-Output 'Ready. Open start.cmd'
