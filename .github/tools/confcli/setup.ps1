$ErrorActionPreference = 'Stop'

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$venvDir = Join-Path $scriptDir '.venv'
$pythonBin = if ($env:PYTHON_BIN) { $env:PYTHON_BIN } else { 'py' }

function Fail($message) {
    Write-Error "confcli setup failed: $message"
    exit 1
}

& $pythonBin --version *> $null
if ($LASTEXITCODE -ne 0) {
    Fail "python executable '$pythonBin' was not found"
}

& $pythonBin -m venv $venvDir
if ($LASTEXITCODE -ne 0) {
    Fail "unable to create virtual environment at $venvDir"
}

$venvPython = Join-Path $venvDir 'Scripts/python.exe'
& $venvPython -m pip --version *> $null
if ($LASTEXITCODE -ne 0) {
    & $venvPython -m ensurepip --upgrade
    if ($LASTEXITCODE -ne 0) {
        Fail "ensurepip failed while bootstrapping pip in $venvDir"
    }
}

& $venvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) {
    Fail 'pip upgrade failed; check Python packaging support and package index access'
}

& $venvPython -m pip install -e $scriptDir
if ($LASTEXITCODE -ne 0) {
    Fail 'editable install failed; verify network/package index access and local package metadata'
}

$confcliExe = Join-Path $venvDir 'Scripts/confcli.exe'
Write-Host "confcli installed in: $venvDir"
Write-Host "Run with:"
Write-Host "  $confcliExe --help"