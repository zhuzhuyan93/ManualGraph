$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$taskPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $taskPython)) {
    if (Get-Command uv -ErrorAction SilentlyContinue) {
        & uv venv --python 3.12 .venv
        if ($LASTEXITCODE -ne 0) { throw 'Could not create the Python environment.' }
        & uv pip install --python $taskPython -r requirements.txt
    } else {
        & python -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.12 or uv, then run this launcher again.' }
        & $taskPython -m pip install -r requirements.txt
    }
    if ($LASTEXITCODE -ne 0) { throw 'Could not install Relate. Check network access and requirements.txt.' }
}
$env:RELATE_TELEMETRY = '0'
Write-Host 'Starting ManualGraph. Open the local URL printed below. Press Ctrl+C here to stop.'
& $taskPython app.py @args
exit $LASTEXITCODE
