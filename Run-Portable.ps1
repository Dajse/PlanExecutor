<#
.SYNOPSIS
  Launcher portable de PlanExecutor (Windows, sin admin).

.DESCRIPTION
  Usa el Python portable de .\portable\python cuando existe (creado por
  setup-portable.ps1); si no, cae al venv myenv3.12 y luego al python de PATH.
  Carga .env.auth (modo + tenant) o lo pide la primera vez, y ofrece:
  ver sesión (login MFA), diagnóstico y ejecución de planes.
#>
$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RepoRoot

$PortablePython = Join-Path $RepoRoot 'portable\python\python.exe'
$VenvPython = Join-Path $RepoRoot 'myenv3.12\Scripts\python.exe'

function Find-RuntimePython {
    if (Test-Path $PortablePython) { return $PortablePython }
    if (Test-Path $VenvPython) { return $VenvPython }
    foreach ($c in @('python', 'python3', 'py')) {
        try {
            $out = & $c --version 2>&1
            if ($LASTEXITCODE -eq 0 -and $out -match 'Python 3\.\d+') { return $c }
        } catch { }
    }
    return $null
}

$Python = Find-RuntimePython
if (-not $Python) {
    Write-Host 'No hay Python disponible. Corre setup-portable.ps1 (sin admin) o setup.ps1.' -ForegroundColor Red
    exit 1
}

# El python portable vive aislado: anteponerlo evita que un python del
# sistema (o sus paquetes) interfiera.
if ($Python -eq $PortablePython) {
    $PortableScripts = Join-Path $RepoRoot 'portable\python\Scripts'
    $env:PATH = "$PortableScripts;$([IO.Path]::GetDirectoryName($PortablePython));$env:PATH"
    $env:PYTHONNOUSERSITE = '1'
}

# Driver portable: setup-portable.ps1 deja en portable\driver-path.txt la
# ruta directa verificada o, si el equipo ya trae un driver registrado
# (17/13/SQL Server), su nombre. No requiere registro ni admin.
function Set-PortableDriver {
    if ($env:SQL_ODBC_DRIVER) { return }
    if (-not (Test-Path $DriverPathFile)) { return }
    $dp = ((Get-Content $DriverPathFile -TotalCount 1) -join '').Trim()
    if (-not $dp) { return }
    if ((Test-Path $dp) -or ($dp -notmatch '[\\/]')) { $env:SQL_ODBC_DRIVER = $dp }
}
$DriverPathFile = Join-Path $RepoRoot 'portable\driver-path.txt'
Set-PortableDriver

$AuthFile = Join-Path $RepoRoot '.env.auth'
function Load-PortableAuth {
    if (-not (Test-Path $AuthFile)) { return }
    foreach ($line in (Get-Content $AuthFile)) {
        if ($line -match '^(PLANEXECUTOR_AUTH)=(auto|cli|browser|device)$') {
            if (-not $env:PLANEXECUTOR_AUTH) { $env:PLANEXECUTOR_AUTH = $Matches[2] }
        } elseif ($line -match '^(PLANEXECUTOR_TENANT_ID)=([A-Za-z0-9.\-]+)$') {
            if (-not $env:PLANEXECUTOR_TENANT_ID) { $env:PLANEXECUTOR_TENANT_ID = $Matches[2] }
        }
    }
}

function Save-PortableAuth {
    $lines = @("PLANEXECUTOR_AUTH=$($env:PLANEXECUTOR_AUTH)")
    if ($env:PLANEXECUTOR_TENANT_ID) { $lines += "PLANEXECUTOR_TENANT_ID=$($env:PLANEXECUTOR_TENANT_ID)" }
    Set-Content -Path $AuthFile -Value $lines -Encoding Ascii
}

function Show-AuthStatus {
    $mode = if ($env:PLANEXECUTOR_AUTH) { $env:PLANEXECUTOR_AUTH } else { 'auto' }
    $tenant = if ($env:PLANEXECUTOR_TENANT_ID) {
        $t = $env:PLANEXECUTOR_TENANT_ID; $t.Substring(0, [Math]::Min(8, $t.Length)) + '…'
    } else { 'no fijado' }
    Write-Host "Modo: $mode | Tenant: $tenant" -ForegroundColor Cyan
}

Load-PortableAuth
if (-not (Test-Path $AuthFile)) {
    Write-Host ''
    Write-Host '== Primera vez: forma de conexión (igual que la opción E del menú) ==' -ForegroundColor Cyan
    Write-Host '  1) auto (defecto)  2) cli  3) browser (MFA)  4) device (MFA sin navegador)'
    $m = Read-Host 'Modo [Enter=auto]'
    $env:PLANEXECUTOR_AUTH = switch ($m) { '2' { 'cli' } '3' { 'browser' } '4' { 'device' } default { 'auto' } }
    $t = Read-Host 'Directory ID del tenant [Enter=saltar]'
    $t = $t.Trim()
    if ($t) { $env:PLANEXECUTOR_TENANT_ID = $t }
    Save-PortableAuth
}

function Invoke-LoginCheck {
    $code = @'
import base64, json, sys
sys.path.insert(0, 'src')
import GenertateCSVv1_PRD as g
try:
    token = g.get_database_token()
except Exception as e:
    print(f"LOGIN_ERROR {e}")
    raise SystemExit(1)
payload = token[0].split('.')[1]
payload += '=' * (-len(payload) % 4)
claims = json.loads(base64.urlsafe_b64decode(payload))
user = claims.get('upn') or claims.get('preferred_username') or claims.get('unique_name') or '?'
print(f"LOGIN_OK user={user} len={len(token[0])}")
'@
    # Con $ErrorActionPreference='Stop', cualquier stderr del python
    # tumbaría el chequeo: bajarlo aquí para mostrar la causa real.
    $prevPref = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $out = & $Python -u -c $code 2>&1
        $rc = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $prevPref
    }
    if ($rc -eq 0) {
        $ok = $out | Where-Object { $_ -match '^LOGIN_OK' } | Select-Object -First 1
        Write-Host "Sesión iniciada como: $($ok -replace '.*user=', '' -replace ' len=.*', '')" -ForegroundColor Green
    } else {
        Write-Host 'No se pudo iniciar sesión:' -ForegroundColor Red
        $detail = $out | Where-Object { $_ -match '^LOGIN_ERROR' } | Select-Object -First 1
        if ($detail) { Write-Host "  $detail" -ForegroundColor Yellow }
        else { $out | Select-Object -Last 3 | ForEach-Object { Write-Host "  $_" -ForegroundColor Yellow } }
    }
}

function Get-PlanProjects {
    Get-ChildItem -Directory 'workspace' -ErrorAction SilentlyContinue | ForEach-Object {
        $plan = Join-Path $_.FullName 'Plan.yml'
        if (Test-Path $plan) { $_ }
    }
}

while ($true) {
    Write-Host ''
    Write-Host '== PlanExecutor portable ==' -ForegroundColor Cyan
    Show-AuthStatus
    Write-Host '  1) Ver sesión actual / iniciar sesión (MFA)'
    Write-Host '  2) Diagnóstico de conexión'
    Write-Host '  3) Ejecutar plan'
    Write-Host '  0) Salir'
    $opt = Read-Host 'Opción'
    switch ($opt) {
        '1' { Invoke-LoginCheck }
        '2' {
            $srv = Read-Host 'Servidor (ej. mi-servidor.database.windows.net)'
            if (-not $srv.Trim()) { Write-Host 'Servidor vacío, se omite.' -ForegroundColor Yellow; continue }
            $db = Read-Host 'Base de datos'
            if ($db.Trim()) { & $Python tools/diagnose_connect.py $srv.Trim() $db.Trim() }
            else { & $Python tools/diagnose_connect.py $srv.Trim() }
        }
        '3' {
            $projects = @(Get-PlanProjects)
            if ($projects.Count -eq 0) { Write-Host 'Sin proyectos con Plan.yml en workspace/.' -ForegroundColor Yellow; continue }
            for ($i = 0; $i -lt $projects.Count; $i++) {
                Write-Host ("  {0}) {1}" -f ($i + 1), $projects[$i].Name) -ForegroundColor Green
            }
            Write-Host '  0) Volver' -ForegroundColor Cyan
            $sel = Read-Host 'Plan'
            if ($sel -match '^\d+$' -and [int]$sel -ge 1 -and [int]$sel -le $projects.Count) {
                $p = $projects[[int]$sel - 1]
                & $Python src/main.py --plan ("workspace/{0}/Plan.yml" -f $p.Name)
            }
        }
        '0' { exit 0 }
        default { Write-Host 'Opción inválida.' -ForegroundColor Red }
    }
}
