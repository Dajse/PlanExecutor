<#
.SYNOPSIS
  Launcher portable de PlanExecutor (Windows, sin admin).

.DESCRIPTION
  Prepara el entorno portable (PATH al python de .\portable\python y
  SQL_ODBC_DRIVER desde portable\driver-path.txt) y abre el MENÚ NORMAL
  de plan_executor.sh vía Git Bash, con las mismas funcionalidades
  (proyectos, opción E de conexión/MFA, ambientes, venv info).
  No instala nada y no requiere admin.
#>
$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RepoRoot

$PortablePython = Join-Path $RepoRoot 'portable\python\python.exe'

if (-not (Test-Path $PortablePython)) {
    Write-Host 'No existe portable\python. Corre primero:' -ForegroundColor Red
    Write-Host '  powershell -ExecutionPolicy Bypass -File setup-portable.ps1 -DriverMsi .\msodbcsql.msi' -ForegroundColor Yellow
    exit 1
}

# El python portable va primero para que Git Bash lo herede en su PATH.
$PortableScripts = Join-Path $RepoRoot 'portable\python\Scripts'
$env:PATH = "$PortableScripts;$([IO.Path]::GetDirectoryName($PortablePython));$env:PATH"
$env:PYTHONNOUSERSITE = '1'

# Driver portable verificado por setup-portable.ps1 (ruta directa o nombre
# registrado en el equipo). La variable manda sobre cualquier default.
$DriverPathFile = Join-Path $RepoRoot 'portable\driver-path.txt'
function Set-PortableDriver {
    if ($env:SQL_ODBC_DRIVER) { return }
    if (-not (Test-Path $DriverPathFile)) { return }
    $dp = ((Get-Content $DriverPathFile -TotalCount 1) -join '').Trim()
    if (-not $dp) { return }
    if ((Test-Path $dp) -or ($dp -notmatch '[\\/]')) { $env:SQL_ODBC_DRIVER = $dp }
}
Set-PortableDriver

# El menú normal es bash: buscar Git for Windows (PATH o rutas típicas).
$bash = $null
try { $bash = (Get-Command bash -ErrorAction Stop).Source } catch { }
if (-not $bash) {
    foreach ($cand in @('C:\Program Files\Git\bin\bash.exe',
                        'C:\Program Files (x86)\Git\bin\bash.exe')) {
        if (Test-Path $cand) { $bash = $cand; break }
    }
}
if (-not $bash) {
    Write-Host 'No se encontró bash. El menú normal requiere Git for Windows (https://git-scm.com/download/win).' -ForegroundColor Red
    Write-Host 'Tras instalarlo, repite Run-Portable.cmd.' -ForegroundColor Yellow
    exit 1
}

& $bash plan_executor.sh @args
exit $LASTEXITCODE
