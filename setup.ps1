[CmdletBinding()]
param([switch]$WithoutTray)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$cache = Join-Path $env:LOCALAPPDATA 'AgentVoice'

function Get-VerifiedFile($url, $destination, $sha256) {
    if ((Test-Path -LiteralPath $destination) -and ((Get-FileHash -LiteralPath $destination).Hash -eq $sha256)) {
        Write-Host "Using verified file: $destination"
        return
    }
    [IO.Directory]::CreateDirectory((Split-Path $destination)) | Out-Null
    $temporary = "$destination.$([guid]::NewGuid()).part"
    try {
        Write-Host "Downloading $url"
        $progress = if ([Console]::IsErrorRedirected) { '--silent' } else { '--progress-bar' }
        & curl.exe --fail --location --retry 2 --connect-timeout 30 --speed-limit 512 --speed-time 90 $progress --show-error --output $temporary $url
        if ($LASTEXITCODE -ne 0) { throw "Download failed: $url" }
        if ((Get-FileHash -LiteralPath $temporary).Hash -ne $sha256) { throw "Unexpected SHA-256 for $url" }
        Move-Item -LiteralPath $temporary -Destination $destination -Force
    } finally {
        if (Test-Path -LiteralPath $temporary) { Remove-Item -LiteralPath $temporary }
    }
}

$uvCommand = Get-Command uv -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
if ($uvCommand) {
    $uv = $uvCommand.Source
} else {
    $archive = Join-Path $cache 'tools\uv-0.13.13.zip'
    Get-VerifiedFile 'https://github.com/astral-sh/uv/releases/download/0.13.13/uv-x86_64-pc-windows-msvc.zip' $archive 'b656d0fee47bfac6d2656743c74131b248aaadcfa7359fa0b0c05b07d8ed576a'
    $tools = Join-Path $cache 'tools\uv-0.13.13'
    Expand-Archive -LiteralPath $archive -DestinationPath $tools -Force
    $uv = (Get-ChildItem -LiteralPath $tools -Recurse -Filter uv.exe | Select-Object -First 1).FullName
}
& $uv sync --project $root --locked --python 3.12
if ($LASTEXITCODE -ne 0) { throw 'Python dependency installation failed.' }

$modelHash = '50081637b602126ee06cb3bc8a744d25651d2da149ee8864b9a379bfdd934437'
if ($env:AGENT_VOICE_MODEL) {
    if ((Get-FileHash -LiteralPath $env:AGENT_VOICE_MODEL).Hash -ne $modelHash) { throw 'AGENT_VOICE_MODEL must point to the supported v5_5_ru.pt.' }
} else {
    Write-Host 'Installing Silero v5_5_ru. Model terms: https://github.com/snakers4/silero-models/blob/master/LICENSE'
    Get-VerifiedFile 'https://models.silero.ai/models/tts/ru/v5_5_ru.pt' (Join-Path $cache 'models\v5_5_ru.pt') $modelHash
}
if (!$WithoutTray) {
    if (!(Get-Command dotnet -CommandType Application -ErrorAction SilentlyContinue)) {
        throw 'Voice and MCP are installed. Install .NET 8 SDK for the tray, or run with -WithoutTray.'
    }
    & dotnet publish (Join-Path $root 'windows\AgentVoice.Desktop') -c Release -o (Join-Path $root 'dist\desktop') --nologo
    if ($LASTEXITCODE -ne 0) { throw 'Tray build failed. Install .NET 8 SDK or use -WithoutTray.' }
    Write-Host "Tray: $root\dist\desktop\AgentVoice.Desktop.exe"
}
Write-Host "Web service: $root\.venv\Scripts\agent-voice.exe"
Write-Host "MCP command: $root\.venv\Scripts\agent-voice-mcp.exe"
