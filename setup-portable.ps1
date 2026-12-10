<#
.SYNOPSIS
  Setup portable de PlanExecutor para Windows SIN permisos de admin.

.DESCRIPTION
  Descarga y configura todo lo necesario bajo .\portable\ (ignorado por git):
    1. Python embeddable (sin instalador) + pip vía get-pip.py.
    2. Dependencias de requirements.txt dentro del python portable.
    3. Driver ODBC 18: extrae su MSI con 'msiexec /a' (no eleva) y lo
       registra POR USUARIO en HKCU (no toca HKLM). Verifica visibilidad
       real con pyodbc.drivers().
  Azure CLI no se instala: la autenticación MFA usa azure-identity
  (navegador / device code), ya implementada en get_database_token().

  Uso típico (todo descargado solo):
    powershell -ExecutionPolicy Bypass -File setup-portable.ps1 -DriverMsi .\msodbcsql.msi
  Si ya existe el driver 18 en el sistema:
    powershell -ExecutionPolicy Bypass -File setup-portable.ps1 -SkipDriver

.PARAMETER PythonVersion
  Versión del embeddable (defecto 3.12.10, verificado 200 en python.org).

.PARAMETER DriverMsi
  Ruta local al MSI x64 de 'ODBC Driver 18 for SQL Server'. También se
  acepta cualquier .\msodbcsql*.msi junto al script si se omite.

.PARAMETER DriverMsiUrl
  URL directa al MSI (para automatizar; Microsoft rota estas URLs por
  versión, por eso no hay default: ver página oficial
  https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server).
#>
param(
    [string]$PythonVersion = '3.12.10',
    [string]$GetPipUrl = 'https://bootstrap.pypa.io/get-pip.py',
    [string]$GetPipPath = '',
    [string]$DriverMsi = '',
    [string]$DriverMsiUrl = '',
    [string]$DriverName = 'ODBC Driver 18 for SQL Server',
    [switch]$SkipDriver,
    [switch]$SkipVCRedistCheck
)

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RepoRoot

$PortableRoot = Join-Path $RepoRoot 'portable'
$PythonDir = Join-Path $PortableRoot 'python'
$PortablePython = Join-Path $PythonDir 'python.exe'
$DriverDir = Join-Path $PortableRoot 'drivers\msodbcsql18'
$OfficialDriverPage = 'https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server'

function Write-Step($msg) { Write-Host "`n== $msg ==" -ForegroundColor Cyan }

function Save-Url($url, $dest) {
    Write-Host "Descargando: $url" -ForegroundColor Yellow
    try {
        Invoke-WebRequest -Uri $url -OutFile $dest -UseBasicParsing
    } catch {
        throw "No se pudo descargar $url : $($_.Exception.Message)"
    }
    if (-not (Test-Path $dest)) { throw "Descarga incompleta: $dest" }
}

# ---------- 1. Python embeddable ----------
Write-Step '1/4 Python portable'
if (-not (Test-Path $PortablePython)) {
    $zipUrl = "https://www.python.org/ftp/python/$PythonVersion/python-$PythonVersion-embed-amd64.zip"
    $zip = Join-Path ([IO.Path]::GetTempPath()) "python-$PythonVersion-embed-amd64.zip"
    Save-Url $zipUrl $zip
    New-Item -ItemType Directory -Force $PythonDir | Out-Null
    Expand-Archive -Path $zip -DestinationPath $PythonDir -Force
    Remove-Item $zip -Force
    Write-Host "Python $PythonVersion en $PythonDir" -ForegroundColor Green
} else {
    Write-Host 'Python portable ya existe, se reutiliza.' -ForegroundColor Green
}

# Habilitar site-packages en el embeddable (viene con 'import site' comentado)
$pth = Get-ChildItem $PythonDir -Filter 'python*._pth' | Select-Object -First 1
if (-not $pth) { throw "No se encontró python*._pth en $PythonDir" }
$ptext = Get-Content $pth.FullName -Raw
if ($ptext -match '#import site') {
    $ptext = $ptext -replace '#import site', 'import site'
    Set-Content -Path $pth.FullName -Value $ptext -Encoding Ascii -NoNewline
    Write-Host 'site-packages habilitado en el embeddable.' -ForegroundColor Green
}

# ---------- 2. pip + requirements ----------
Write-Step '2/4 pip y dependencias'
$pipOk = $false
try {
    & $PortablePython -m pip --version 2>$null | Out-Null
    $pipOk = ($LASTEXITCODE -eq 0)
} catch { $pipOk = $false }
if (-not $pipOk) {
    if ($GetPipPath -and (Test-Path $GetPipPath)) {
        $getPip = $GetPipPath
    } else {
        $getPip = Join-Path ([IO.Path]::GetTempPath()) 'get-pip.py'
        try {
            Save-Url $GetPipUrl $getPip
        } catch {
            throw "Sin pip y sin descarga ($GetPipUrl). Si hay proxy corporativo, baja get-pip.py a mano y repite con -GetPipPath <ruta>."
        }
    }
    & $PortablePython $getPip --no-warn-script-location
    if ($LASTEXITCODE -ne 0) { throw 'get-pip.py falló.' }
    if (-not $GetPipPath) { Remove-Item $getPip -Force -ErrorAction SilentlyContinue }
}
& $PortablePython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw 'Fallo la actualización de pip.' }
& $PortablePython -m pip install --no-warn-script-location -r (Join-Path $RepoRoot 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Fallo la instalación de requirements.txt.' }
Write-Host 'Dependencias listas en el python portable.' -ForegroundColor Green

# ---------- 3. Driver ODBC 18 por ruta directa (sin registro, sin admin) ----------
Write-Step '3/4 Driver ODBC 18 (ruta directa, sin registro)'

function Get-VisibleDrivers {
    $out = & $PortablePython -c "import pyodbc; print('\n'.join(pyodbc.drivers()))" 2>$null
    if ($LASTEXITCODE -ne 0) { return @() }
    return @($out)
}

# Si no hay driver 18, se acepta lo que el equipo ya traiga registrado
# (no requiere admin porque ya está instalado a nivel máquina).
$DriverFallbacks = @('ODBC Driver 17 for SQL Server', 'ODBC Driver 13 for SQL Server', 'SQL Server')

function Test-SystemDriver {
    return ((Get-VisibleDrivers) -contains $DriverName)
}

function Test-VCRuntime {
    $key = 'HKLM:\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64'
    try {
        $v = (Get-ItemProperty -Path $key -ErrorAction Stop).Version
        return [bool]$v
    } catch { return $false }
}

function Resolve-DriverMsi {
    if ($DriverMsi -and (Test-Path $DriverMsi)) { return (Resolve-Path $DriverMsi).Path }
    if ($DriverMsiUrl) {
        $dest = Join-Path ([IO.Path]::GetTempPath()) 'msodbcsql18.msi'
        Save-Url $DriverMsiUrl $dest
        return $dest
    }
    $local = Get-ChildItem $RepoRoot -Filter 'msodbcsql*.msi' | Select-Object -First 1
    if ($local) { return $local.FullName }
    return $null
}

function Find-DriverDll($root) {
    # El MSI x64 trae ambas arquitecturas: preferir la de 64 bits y
    # comprobar carga real con el python portable (descarta la de 32 bits
    # y detecta VC++ faltante por el mismo camino).
    $cands = Get-ChildItem $root -Recurse -Filter 'msodbcsql18.dll' -ErrorAction SilentlyContinue
    if (-not $cands) { return $null }
    $ordered = $cands | Sort-Object { if ($_.FullName -match '64|x64|System64') { 0 } else { 1 } }
    # $ErrorActionPreference='Stop' convierte el traceback de un load
    # fallido en error terminante: bajarlo aquí para probar todos los
    # candidatos y reportar el motivo real (última línea del traceback).
    $prevPref = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        foreach ($c in $ordered) {
            $out = & $PortablePython -c "import ctypes; ctypes.WinDLL(r'$($c.FullName)')" 2>&1
            if ($LASTEXITCODE -eq 0) { return $c.FullName }
            $last = (($out | Select-Object -Last 1).ToString()).Trim()
            Write-Host "  no carga: $($c.FullName)" -ForegroundColor DarkGray
            if ($last) { Write-Host "    motivo: $last" -ForegroundColor DarkGray }
        }
    } finally {
        $ErrorActionPreference = $prevPref
    }
    return $null
}

if ($SkipDriver) {
    Write-Host 'Driver omitido por -SkipDriver.' -ForegroundColor Yellow
} else {
    $visible = Get-VisibleDrivers
    if ($visible -contains $DriverName) {
        Write-Host "Driver '$DriverName' ya visible, no se toca nada." -ForegroundColor Green
    } else {
        $fb = @($DriverFallbacks | Where-Object { $visible -contains $_ }) | Select-Object -First 1
        if ($fb) {
            Set-Content -Path (Join-Path $PortableRoot 'driver-path.txt') -Value $fb -Encoding Ascii -NoNewline
            Write-Host "Sin driver 18, pero el equipo trae '$fb': se usará ese (ya instalado, sin admin)." -ForegroundColor Green
        }
    }
    if (-not (Test-Path (Join-Path $PortableRoot 'driver-path.txt')) -and -not ($visible -contains $DriverName)) {
    $msi = Resolve-DriverMsi
    if (-not $msi) {
        Write-Host ''
        Write-Host 'No hay driver 18/17/13 registrado y no se encontro el MSI.' -ForegroundColor Yellow
        Write-Host "  1. Descargalo de: $OfficialDriverPage" -ForegroundColor Yellow
        Write-Host "     (boton 'Download ODBC Driver 18 for SQL Server (x64)', archivo msodbcsql.msi)" -ForegroundColor Yellow
        Write-Host '  2. Pon el .msi junto a este script y repite, o pasa -DriverMsi .\msodbcsql.msi' -ForegroundColor Yellow
        Write-Host '     (o -DriverMsiUrl <url-directa> para automatizar).' -ForegroundColor Yellow
        Write-Host '  3. O repite con -SkipDriver si un admin ya instalo el driver 18.' -ForegroundColor Yellow
        throw 'Falta el MSI del driver ODBC 18.'
    }
    Write-Host "Extrayendo MSI (msiexec /a, sin elevación): $msi" -ForegroundColor Yellow
    New-Item -ItemType Directory -Force $DriverDir | Out-Null
    $proc = Start-Process msiexec -ArgumentList "/a `"$msi`" TARGETDIR=`"$DriverDir`" /qn" -Wait -PassThru
    if ($proc.ExitCode -ne 0) { throw "msiexec /a falló con código $($proc.ExitCode)." }

    $dll = Find-DriverDll $DriverDir
    if (-not $dll) {
        if (-not $SkipVCRedistCheck -and -not (Test-VCRuntime)) {
            Write-Host 'No cargó ningún msodbcsql18.dll y falta VC++ 14 x64 en el equipo.' -ForegroundColor Red
            Write-Host 'Pide a soporte instalar https://aka.ms/vc14/vc_redist.x64.exe (requiere admin, una sola vez),' -ForegroundColor Yellow
            Write-Host 'o usa un equipo que ya lo tenga (viene con Office y muchas apps).' -ForegroundColor Yellow
        }
        throw 'No se encontró un msodbcsql18.dll x64 utilizable en la extracción.'
    }
    Write-Host "Driver utilizable: $dll" -ForegroundColor Green

    # El Driver Manager de Windows solo lee drivers de HKLM (el registro
    # HKCU no alcanza): en vez de registrar, se usa la ruta directa del DLL
    # vía SQL_ODBC_DRIVER. Se prueba contra un servidor inexistente: si el
    # error es de red/login (no IM002), la ruta es aceptada.
    $esc = $dll.Replace('\', '\\')
    $prevPref = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $probe = & $PortablePython -c "import pyodbc; pyodbc.connect('DRIVER={$esc};SERVER=127.0.0.1;DATABASE=x;TrustServerCertificate=Yes;', timeout=5)" 2>&1 | Out-String
    } finally {
        $ErrorActionPreference = $prevPref
    }
    if ($probe -match 'IM002') {
        throw 'El Driver Manager no acepta la ruta directa (IM002) y no hay ningun driver registrado. Pide instalar el driver 18 con admin (una vez) y repite con -SkipDriver.'
    }
    $DriverPathFile = Join-Path $PortableRoot 'driver-path.txt'
    Set-Content -Path $DriverPathFile -Value $dll -Encoding Ascii -NoNewline
    Write-Host "Verificado: DRIVER por ruta directa aceptado. Guardado en driver-path.txt" -ForegroundColor Green
    Write-Host 'Sin toques al registro: el launcher exporta SQL_ODBC_DRIVER solo.' -ForegroundColor Green
    }
}

if (-not $SkipVCRedistCheck -and -not (Test-VCRuntime)) {
    Write-Host 'Aviso: no se detectó VC++ 14 x64; si la conexión falla al cargar el driver, instalar https://aka.ms/vc14/vc_redist.x64.exe (admin, una vez).' -ForegroundColor Yellow
}

# ---------- 4. Launcher ----------
Write-Step '4/4 Launcher'
if (-not (Test-Path (Join-Path $RepoRoot 'Run-Portable.ps1'))) {
    throw 'Falta Run-Portable.ps1 junto a este script.'
}
Write-Host ''
Write-Host 'Portable listo. Uso:' -ForegroundColor Green
Write-Host '  1. Doble clic en Run-Portable.cmd (o .\Run-Portable.ps1)' -ForegroundColor Green
Write-Host '  2. Primera vez: elige modo (3=browser MFA, 4=device) y pega tu tenant.' -ForegroundColor Green
Write-Host '  3. Opción 1 del menú inicia sesión; luego ejecuta planes sin admin.' -ForegroundColor Green
