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
Write-Host "[Run-Portable] Iniciando en $RepoRoot (PowerShell $($PSVersionTable.PSVersion))" -ForegroundColor DarkGray

$PortablePython = Join-Path $RepoRoot 'portable\python\python.exe'
Write-Host "[Run-Portable] Python portable: $PortablePython" -ForegroundColor DarkGray

if (-not (Test-Path $PortablePython)) {
    Write-Host 'No existe portable\python. Corre primero:' -ForegroundColor Red
    Write-Host '  powershell -ExecutionPolicy Bypass -File setup-portable.ps1 -DriverMsi .\msodbcsql.msi' -ForegroundColor Yellow
    exit 1
}

# El python portable va primero para que Git Bash lo herede en su PATH.
$PortableScripts = Join-Path $RepoRoot 'portable\python\Scripts'
$env:PATH = "$PortableScripts;$([IO.Path]::GetDirectoryName($PortablePython));$env:PATH"
$env:PYTHONNOUSERSITE = '1'
Write-Host '[Run-Portable] PATH preparado con el python portable.' -ForegroundColor DarkGray

# TLS corporativo (proxies con CA propia): verificar que Azure pueda alcanzar
# Microsoft, no solo que el paquete esté instalado.
try {
    & $PortablePython -c "import pip_system_certs, requests; r=requests.get('https://login.microsoftonline.com/common/v2.0/.well-known/openid-configuration', timeout=20); r.raise_for_status(); print('TLS corporativo OK')"
    if ($LASTEXITCODE -ne 0) { throw 'La prueba HTTPS falló' }
} catch {
    Write-Host '[Run-Portable] No se pudo validar TLS corporativo hacia Microsoft.' -ForegroundColor Yellow
    Write-Host '  Instala pip-system-certs y repite: .\setup-portable.ps1' -ForegroundColor Yellow
}

# El menú Bash activa myenv3.12. Validarlo explícitamente evita que el
# certificado funcione solo en el launcher pero falle dentro de MFA.
$VenvPython = Join-Path $RepoRoot 'myenv3.12\Scripts\python.exe'
if (Test-Path $VenvPython) {
    try {
        & $VenvPython -c "import pip_system_certs, requests; r=requests.get('https://login.microsoftonline.com/common/v2.0/.well-known/openid-configuration', timeout=20); r.raise_for_status(); print('TLS corporativo myenv OK')"
        if ($LASTEXITCODE -ne 0) { throw 'La prueba HTTPS de myenv falló' }
    } catch {
        Write-Host '[Run-Portable] myenv3.12 no tiene TLS corporativo válido.' -ForegroundColor Yellow
        Write-Host '  Ejecuta: .\myenv3.12\Scripts\python.exe -m pip install pip-system-certs' -ForegroundColor Yellow
    }
}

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
if ($env:SQL_ODBC_DRIVER) { Write-Host "[Run-Portable] SQL_ODBC_DRIVER=$env:SQL_ODBC_DRIVER" -ForegroundColor DarkGray }

# Azure CLI / AzureCliCredential: reutilizar el mismo bundle corporativo
# que demuestra a login.microsoftonline.com como confiable.
$AzureCliCabundle = Join-Path $env:ProgramData 'AzureCLI\ca-bundle-corporate.pem'
if ((Test-Path $AzureCliCabundle) -and -not $env:REQUESTS_CA_BUNDLE) {
    $env:REQUESTS_CA_BUNDLE = $AzureCliCabundle
    Write-Host '[Run-Portable] REQUESTS_CA_BUNDLE configurado para Azure CLI.' -ForegroundColor DarkGray
}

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

Write-Host "[Run-Portable] Abriendo el menu con: $bash" -ForegroundColor DarkGray
& $bash plan_executor.sh @args
Write-Host "[Run-Portable] Menu terminado (codigo $LASTEXITCODE)." -ForegroundColor DarkGray
exit $LASTEXITCODE