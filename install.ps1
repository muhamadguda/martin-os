<#
Installs MARTIN on Windows for the current user. Safe to run again: what is there already stays.

  .\install.ps1                 says what it will do, asks once, does it
  .\install.ps1 -Check          only says it
  .\install.ps1 -Yes -Speech -SignIn     no question; with the voice (770 MB); starts at sign-in
#>
param([switch]$Check, [switch]$Yes, [switch]$Speech, [switch]$SignIn)
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$venv = Join-Path $env:LOCALAPPDATA 'martin\venv'
$python = Join-Path $venv 'Scripts\python.exe'
$bin = Join-Path $HOME '.local\bin'

function Find-Python {
    foreach ($p in @("$env:LOCALAPPDATA\Programs\Python\Python312\python.exe", "$env:ProgramFiles\Python312\python.exe")) { if (Test-Path $p) { return $p } }
    if (Get-Command py.exe -ErrorAction SilentlyContinue) {
        $p = & py.exe -3.12 -c 'import sys; print(sys.executable)' 2>$null
        if ($LASTEXITCODE -eq 0) { return $p }
    }
}
function Find-Smooth {
    foreach ($p in @((Join-Path $here 'smooth.exe'), (Join-Path $here '..\smooth\target\release\smooth.exe'))) { if (Test-Path $p) { return (Resolve-Path $p).Path } }
}
function Invoke-Step([string]$what, [scriptblock]$do) {
    Write-Host "  $what" -NoNewline
    $global:LASTEXITCODE = 0
    $said = & $do 2>&1
    if ($LASTEXITCODE -ne 0) { Write-Host ''; $said | Select-Object -Last 8 | Out-Host; throw "This step didn't work: $what" }
    Write-Host '  done' -ForegroundColor Green
}

if ([Environment]::OSVersion.Version.Build -lt 19041) { throw 'MARTIN needs Windows 10 version 2004 or newer.' }
if (-not [Environment]::Is64BitOperatingSystem) { throw 'MARTIN needs 64-bit Windows.' }
$base = Find-Python
$claude = (Get-Command claude -ErrorAction SilentlyContinue) -or (Test-Path (Join-Path $bin 'claude.exe'))
$smooth = Find-Smooth
$installed = Test-Path (Join-Path $env:LOCALAPPDATA 'Programs\Smooth\smooth.exe')
$voice = Test-Path (Join-Path $HOME '.local\share\martin\asr\parakeet-tdt-0.6b-v2\encoder-model.int8.onnx')

# Smooth is the smooth.exe of the newest release. The repository is private, so it takes GitHub's own program, signed in.
$repo = 'muhamadguda/martin-os'
$fetch = -not $smooth -and -not $installed -and (Get-Command gh -ErrorAction SilentlyContinue)

$plan = @()
if (-not $base) { $plan += 'Python 3.12 from python.org, through winget (about 30 MB)' }
if (-not (Test-Path $python)) { $plan += "MARTIN's own Python environment in $venv (about 900 MB with its packages from pypi.org)" }
else { $plan += "Check the packages in $venv and add what is missing" }
$plan += "The commands martin, martin-web and martin-ui in $bin"
if ($Speech -and -not $voice) { $plan += 'The voice and the models that hear you (770 MB, from Hugging Face, GitHub and alphacephei.com)' }
if ($SignIn) { $plan += 'Start MARTIN when you sign in' }
if ($smooth -and -not $installed) { $plan += "Smooth, MARTIN's look, from $smooth" }
if ($fetch) { $plan += "Smooth, MARTIN's look, from the newest release of $repo (5 MB)" }
elseif (-not $smooth -and -not $installed) { Write-Host "Smooth isn't here. For it, install GitHub's gh, run 'gh auth login', and start this again." -ForegroundColor Yellow }
Write-Host "`nMARTIN`n" -ForegroundColor Cyan
$plan | ForEach-Object { Write-Host "  - $_" }
if (-not $claude) { Write-Host "`nMARTIN thinks with Claude Code, which isn't here yet. Get it at https://claude.com/claude-code and sign in; the rest works without it." -ForegroundColor Yellow }
if ($Check) { return }
if (-not $Yes -and (Read-Host "`nGo ahead? (y/n)") -notmatch '^\s*y') { Write-Host 'Nothing was changed.'; return }
Write-Host ''

if (-not $base) {
    if (-not (Get-Command winget.exe -ErrorAction SilentlyContinue)) { throw 'Install Python 3.12 from https://www.python.org/downloads/ and run this again.' }
    Invoke-Step 'Python 3.12' { winget install --id Python.Python.3.12 -e --scope user --silent --accept-package-agreements --accept-source-agreements }
    $base = Find-Python
    if (-not $base) { throw 'Python was installed but I cannot find it. Sign out and in, then run this again.' }
}
if (-not (Test-Path $python)) { Invoke-Step 'His own environment' { & $base -m venv $venv } }
Invoke-Step 'Packages (some minutes the first time)' { & $python -m pip install --quiet --disable-pip-version-check -r (Join-Path $here 'requirements-windows.txt') }
$more = @(); if ($Speech) { $more += '--speech' }; if ($SignIn) { $more += '--autostart' }
Invoke-Step 'Commands' { & $python -X utf8 (Join-Path $here 'tools\install_windows.py') @more }
$path = [Environment]::GetEnvironmentVariable('Path', 'User')
if (($path -split ';') -notcontains $bin) {
    [Environment]::SetEnvironmentVariable('Path', ($path.TrimEnd(';') + ';' + $bin).TrimStart(';'), 'User')
    Write-Host "  $bin is on your path in new terminals"
}
if ($fetch) {
    Invoke-Step 'Smooth from GitHub' { gh release download -R $repo -p smooth.exe -D $here --clobber }
    $smooth = Find-Smooth
}
if ($smooth -and -not $installed) { Invoke-Step 'Smooth' { Start-Process -Wait -FilePath $smooth -ArgumentList '--install' } }
if (-not (Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" | Where-Object { $_.CommandLine -match 'martin\.host\.supervise' })) {
    Start-Process -FilePath (Join-Path $venv 'Scripts\pythonw.exe') -ArgumentList '-X', 'utf8', '-m', 'martin.host.supervise' -WorkingDirectory $here
}
Write-Host "`nMARTIN is running. What is left is yours to decide: say `"Martin, open setup`" or run`n`n  martin setup`n" -ForegroundColor Cyan
