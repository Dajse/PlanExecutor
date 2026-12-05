<#
.SYNOPSIS
  Setup inicial de PlanExecutor en Windows (PowerShell 5.1+).
  Crea el entorno virtual, instala las dependencias y corre el pre-chequeo ODBC.

.DESCRIPTION
  Equivalente Windows de setup.sh. No requiere admin ni activar el entorno:
  usa el python del venv directamente para evitar problemas de ExecutionPolicy.
  El driver ODBC 18 y Azure CLI se instalan aparte (requieren admin/instalador).

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File setup.ps1
#>
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $MyInvocation.MyCommand.Path)

function Test-PythonVersion($exe, $extraArg) {
    try {
        if ($extraArg) { $out = & $exe $extraArg --version 2>&1 }
        else { $out = & $exe --version 2>&1 }
        return ($LASTEXITCODE -eq 0 -and $out -match 'Python 3\.\d+')
    } catch { return $false }
}

function Find-Python {
    if (Test-PythonVersion 'py' '-3.12') { return @{ Exe = 'py'; ExtraArg = '-3.12' } }
    if (Test-PythonVersion 'python' $null) { return @{ Exe = 'python'; ExtraArg = $null } }
    if (Test-PythonVersion 'python3' $null) { return @{ Exe = 'python3'; ExtraArg = $null } }
    return $null
}

function New-Venv($exe, $extraArg, $dir) {
    if ($extraArg) { & $exe $extraArg -m venv $dir }
    else { & $exe -m venv $dir }
    return $LASTEXITCODE
}

$py = Find-Python
if (-not $py) {
    Write-Host 'No se encontro Python 3. Descargalo de https://www.python.org/downloads/ (marca "Add python.exe to PATH").' -ForegroundColor Red
    exit 1
}
Write-Host "Usando: $($py.Exe) $($py.ExtraArg)" -ForegroundColor Cyan

# 1. Entorno virtual (reutiliza el existente si ya esta creado).
# En Windows el interprete vive en Scripts\; en macOS/Linux, en bin/.
if ($IsWindows) { $VenvPythonRel = 'myenv3.12/Scripts/python.exe' }
else { $VenvPythonRel = 'myenv3.12/bin/python' }

if (-not (Test-Path $VenvPythonRel)) {
    Write-Host 'Creando entorno virtual myenv3.12...' -ForegroundColor Cyan
    if ((New-Venv $py.Exe $py.ExtraArg 'myenv3.12') -ne 0) { throw 'Fallo la creacion del entorno virtual.' }
} else {
    Write-Host 'Entorno myenv3.12 ya existe, se reutiliza.' -ForegroundColor Cyan
}
$VenvPython = Join-Path (Get-Location) $VenvPythonRel

# 2. Dependencias (con el python del venv: no hace falta activarlo)
Write-Host 'Instalando dependencias...' -ForegroundColor Cyan
& $VenvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw 'Fallo la actualizacion de pip.' }
& $VenvPython -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Fallo la instalacion de requirements.txt.' }

# 3. Pre-chequeo ODBC (no fatal: el driver se instala con admin, fuera de pip)
try {
    & $VenvPython tools/check_odbc.py
    if ($LASTEXITCODE -ne 0) {
        Write-Host 'Revisa el diagnostico ODBC de arriba antes de ejecutar.' -ForegroundColor Yellow
    }
} catch {
    Write-Host 'Revisa el diagnostico ODBC de arriba antes de ejecutar.' -ForegroundColor Yellow
}

Write-Host ''
Write-Host 'Entorno listo. Activalo con:' -ForegroundColor Green
if ($IsWindows) { Write-Host '  .\myenv3.12\Scripts\Activate.ps1' }
else { Write-Host '  source myenv3.12/bin/activate' }
Write-Host 'Y ejecuta un plan con:' -ForegroundColor Green
if ($IsWindows) { Write-Host '  python src\main.py --plan workspace\VB-XXXX\Plan.yml' }
else { Write-Host '  python src/main.py --plan workspace/VB-XXXX/Plan.yml' }
Write-Host 'Recuerda iniciar sesion con `az login` antes de ejecutar.' -ForegroundColor Yellow
