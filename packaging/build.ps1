# Build the Windows release: test, package, self-test, ZIP, installer, checksums.
# Usage (from the project root):  powershell -ExecutionPolicy Bypass -File packaging\build.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Create .venv and install requirements-dev.txt first (see README).' }
$version = '2.1.0'

function Invoke-Step([string]$name, [scriptblock]$command) {
    Write-Host "== $name"
    & $command
    if ($LASTEXITCODE -ne 0) { throw "$name failed with exit code $LASTEXITCODE" }
}

Invoke-Step 'Tests' { & $python -m pytest -q -p no:warnings }
Invoke-Step 'Icon' { & $python packaging\make_icon.py }
Invoke-Step 'Licences' { & $python packaging\collect_licenses.py }
Invoke-Step 'PyInstaller' { & $python -m PyInstaller --noconfirm --clean --log-level WARN packaging\veilforge.spec }

$app = Join-Path $root 'dist\VeilForge'
Copy-Item LICENSE, THIRD_PARTY_NOTICES.md $app
Copy-Item build\licenses (Join-Path $app 'licenses') -Recurse -Force

Write-Host '== Self-test of the packaged application'
$report = Join-Path $root 'build\selftest.txt'
Remove-Item $report -ErrorAction SilentlyContinue
$oldPath, $oldData = $env:PATH, $env:VEILFORGE_DATA_DIR
try {
    # Hide any installed Python so the build has to be self-contained.
    $env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
    $env:VEILFORGE_DATA_DIR = Join-Path $root 'build\selftest-data'
    $run = Start-Process (Join-Path $app 'VeilForge.exe') -ArgumentList '--selftest', "`"$report`"" -Wait -PassThru
} finally {
    $env:PATH, $env:VEILFORGE_DATA_DIR = $oldPath, $oldData
}
Get-Content $report -Encoding UTF8
if ($run.ExitCode -ne 0) { throw 'The packaged application failed its self-test.' }

New-Item -ItemType Directory -Force release | Out-Null
Remove-Item release\* -Force -ErrorAction SilentlyContinue
Write-Host '== Portable ZIP'
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = Join-Path $root "release\VeilForge-$version-Portable-x64.zip"
foreach ($attempt in 1..6) {
    try {
        Remove-Item $zip -ErrorAction SilentlyContinue
        # Antivirus scanners can briefly hold freshly built files open.
        [IO.Compression.ZipFile]::CreateFromDirectory($app, $zip, 'Optimal', $true)
        break
    } catch {
        if ($attempt -eq 6) { throw }
        Start-Sleep -Seconds 5
    }
}

$iscc = @(
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if ($iscc) {
    Invoke-Step 'Installer' { & $iscc /Qp packaging\installer.iss }
} else {
    Write-Warning 'Inno Setup 6 not found: the installer was not built.'
}

Write-Host '== Checksums'
Get-ChildItem release -File | Where-Object Name -ne 'SHA256SUMS.txt' | ForEach-Object {
    "{0}  {1}" -f (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower(), $_.Name
} | Set-Content release\SHA256SUMS.txt -Encoding ascii
Get-ChildItem release | Format-Table Name, @{n = 'MB'; e = { [math]::Round($_.Length / 1MB, 1) } } -AutoSize
