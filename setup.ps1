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
    # Orden: launcher py (Windows), python3 (canónico en Unix; evita shims
    # 'python' rotos como pyenv sin ssl) y python como último recurso.
    if (Test-PythonVersion 'py' '-3.12') { return @{ Exe = 'py'; ExtraArg = '-3.12' } }
    if (Test-PythonVersion 'python3' $null) { return @{ Exe = 'python3'; ExtraArg = $null } }
    if (Test-PythonVersion 'python' $null) { return @{ Exe = 'python'; ExtraArg = $null } }
    return $null
}

function New-Venv($exe, $extraArg, $dir) {
    if ($extraArg) { & $exe $extraArg -m venv $dir }
    else { & $exe -m venv $dir }
    return $LASTEXITCODE
}

$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'

$py = Find-Python
if (-not $py) {
    Write-Host 'No se encontro Python 3. Descargalo de https://www.python.org/downloads/ (marca "Add python.exe to PATH").' -ForegroundColor Red
    exit 1
}
Write-Host "Usando: $($py.Exe) $($py.ExtraArg)" -ForegroundColor Cyan

# 1. Entorno virtual (reutiliza el existente si ya esta creado).
# En Windows el interprete vive en Scripts\; en macOS/Linux, en bin/.
# NOTA: $IsWindows solo existe en PowerShell 6+. En Windows PowerShell 5.1
# es $null y caia en la rama Linux (bin/python). Deteccion compatible:
$OnWindows = $false
if (Test-Path variable:global:IsWindows) { $OnWindows = [bool]$IsWindows }
elseif ($PSVersionTable.PSEdition -eq 'Desktop' -or $env:OS -eq 'Windows_NT') { $OnWindows = $true }

function Get-VenvPythonRel {
    # Resuelve por existencia real, no solo por OS: cubre venvs ya creados
    # con Git Bash (Scripts/) o WSL/copiados (bin/) en cualquier plataforma.
    $order = if ($OnWindows) {
        @('myenv3.12/Scripts/python.exe', 'myenv3.12/Scripts/python', 'myenv3.12/bin/python')
    } else {
        @('myenv3.12/bin/python', 'myenv3.12/bin/python3', 'myenv3.12/Scripts/python.exe')
    }
    foreach ($c in $order) { if (Test-Path $c) { return $c } }
    return $null
}

$VenvPythonRel = Get-VenvPythonRel
if (-not $VenvPythonRel) {
    Write-Host 'Creando entorno virtual myenv3.12...' -ForegroundColor Cyan
    if ((New-Venv $py.Exe $py.ExtraArg 'myenv3.12') -ne 0) { throw 'Fallo la creacion del entorno virtual.' }
    $VenvPythonRel = Get-VenvPythonRel
    if (-not $VenvPythonRel) { throw 'Se creo el venv pero no se encontro su python (Scripts/python.exe ni bin/python).' }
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
if ($OnWindows) { Write-Host '  .\myenv3.12\Scripts\Activate.ps1' }
else { Write-Host '  source myenv3.12/bin/activate' }
Write-Host 'Y ejecuta un plan con:' -ForegroundColor Green
if ($OnWindows) { Write-Host '  python src\main.py --plan workspace\VB-XXXX\Plan.yml' }
else { Write-Host '  python src/main.py --plan workspace/VB-XXXX/Plan.yml' }
Write-Host 'Recuerda iniciar sesion con `az login` antes de ejecutar.' -ForegroundColor Yellow
