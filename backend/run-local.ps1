param([switch]$Setup, [switch]$ImportCurrent)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$env:PYTHONPATH = @($PSScriptRoot, $env:PYTHONPATH) -join [IO.Path]::PathSeparator

# Prefer the project interpreter; use the existing supported fallback on this PC.
$pythonArgs = @()
$probe = 'import fastapi, sqlalchemy, psycopg, uvicorn, alembic'
$ready = $false
foreach ($environment in '.venv', '.venv-local') {
    $python = Join-Path $PSScriptRoot "$environment/Scripts/python.exe"
    if (!(Test-Path -LiteralPath $python)) { continue }
    try {
        & $python -c $probe 2>$null
        $ready = ($LASTEXITCODE -eq 0)
    } catch { $ready = $false }
    if ($ready) { break }
}
if (!$ready) {
    $python = (Get-Command python -ErrorAction Stop).Source
    $paths = @($PSScriptRoot)
    $pure = Join-Path $PSScriptRoot '../artifacts/apcotex-pure-runtime'
    $deps = Join-Path $PSScriptRoot '.venv-local/Lib/site-packages'
    if (Test-Path -LiteralPath $pure) { $paths += (Resolve-Path $pure).Path }
    if (Test-Path -LiteralPath $deps) { $paths += (Resolve-Path $deps).Path }
    $env:PYTHONPATH = $paths -join [IO.Path]::PathSeparator
    $pythonArgs = @('-S')
    & $python @pythonArgs -c $probe
    if ($LASTEXITCODE -ne 0) { throw 'Install backend dependencies first (see README).' }
}
$script = 'scripts/run_local.py'
$arguments = @()
if ($Setup) {
    $script = 'scripts/setup_local.py'
    if ($ImportCurrent) { $arguments += '--import-current' }
}
& $python @pythonArgs $script @arguments
exit $LASTEXITCODE
