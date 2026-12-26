# Sets up everything on native Windows. Usage:  .\setup.ps1   then   .\run.ps1
# The environment lives outside the project, because long Windows paths can break the installation.
$ErrorActionPreference = 'Stop'
$venv = Join-Path $env:USERPROFILE '.venvs\safe-arm'
$py = Join-Path $venv 'Scripts\python.exe'
if (-not (Test-Path $py)) { py -3.12 -m venv $venv }
& $py -m pip install --disable-pip-version-check -r (Join-Path $PSScriptRoot 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Installing the packages failed.' }
Write-Host "`nReady. Models are separate because they are large:"
Write-Host "  $py scripts\get_models.py hand speech     (about 150 MB, hand control and English voice)"
Write-Host "  $py scripts\get_models.py world           (486 MB, voice in French, Spanish and Hindi)"
Write-Host "  $py scripts\get_models.py language        (3.1 GB download, about 1.6 GB kept, free wording)"
