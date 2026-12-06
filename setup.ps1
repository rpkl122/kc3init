param([string]$Blender, [string]$FFmpeg, [string]$FFprobe)
$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
try {
    if ($Blender) { $env:TOWN_BLENDER = $Blender }
    if ($FFmpeg) { $env:TOWN_FFMPEG = $FFmpeg }
    if ($FFprobe) { $env:TOWN_FFPROBE = $FFprobe }
    function Run([string]$Program, [string[]]$Arguments) {
        & $Program @Arguments
        if ($LASTEXITCODE -ne 0) { throw "$Program exited with $LASTEXITCODE" }
    }
    Run git @("submodule", "update", "--init", "--recursive")
    Run py @("-3.12", "-m", "venv", ".venv")
    $Python = Join-Path $PSScriptRoot ".venv/Scripts/python.exe"
    Run $Python @("-m", "pip", "install", "--only-binary=:all:", "-r", "requirements-windows.lock")
    Run $Python @("-m", "town", "setup-models")
    Run $Python @("-m", "town", "doctor")
    Run $Python @("-m", "town", "audition")
    Run $Python @("-m", "town", "preview", "smoke", "--profile", "test")
} finally {
    Pop-Location
}
