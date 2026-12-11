# PlanExecutor 2.0

Ejecutor de planes SQL contra Azure SQL / SQL Server. Cada proyecto define un
`Plan.yml` con pasos SQL, el menú los ejecuta y deja reportes y CSV en `Result/`.

## Requisitos

- Python 3.12
- [ODBC Driver 18 for SQL Server](https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server)
  (en macOS: `brew install unixodbc msodbcsql18`; en Windows: instalador x64
  + Visual C++ Redistributable x64)
- [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli) con sesión
  iniciada (`az login`) y acceso a los servidores destino
- En Windows: [Git for Windows](https://git-scm.com/download/win) (aporta Git Bash)

## Instalación

```bash
bash setup.sh
```

Crea el entorno `myenv3.12`, instala `requirements.txt` y corre un
pre-chequeo ODBC (no fatal: el driver se instala con permisos de admin,
fuera de `pip`). Actívalo con:

```bash
source myenv3.12/bin/activate          # macOS / Linux
source myenv3.12/Scripts/activate      # Git Bash en Windows
```

En Windows nativo (PowerShell) usa en su lugar:

```powershell
powershell -ExecutionPolicy Bypass -File setup.ps1
.\myenv3.12\Scripts\Activate.ps1
```

## Instalación portable (Windows sin admin)

Todo queda bajo `.\portable\` (ignorado por git), sin instalar nada en el
equipo. El orden importa: primero se construye, después se usa.

**1. Construir (una sola vez):**

```powershell
powershell -ExecutionPolicy Bypass -File setup-portable.ps1 -DriverMsi .\msodbcsql.msi
```

Esto descarga Python 3.12 portable + pip, instala `requirements.txt` y
extrae el driver ODBC 18 para usarlo por **ruta directa** (sin registro ni
elevación; el propio script verifica que el Driver Manager la acepta). El MSI
x64 se baja de la [página oficial del driver](https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server)
y se pone junto al script (o se pasa `-DriverMsiUrl`). Si el equipo ya trae
driver 18/17/13 registrado se usa ese sin más; si no hay ninguno, el driver
18 se instala con admin **una sola vez** y después todo sigue sin admin
con `-SkipDriver`.

**2. Usar (todos los días):**

```powershell
.\Run-Portable.cmd
```

Prepara el entorno portable y abre el **mismo menú normal**
(`plan_executor.sh` vía Git Bash, requerido): proyectos, opción `E` de
conexión/MFA, ambientes y todo lo demás, sin instalar nada.

## Uso

```bash
bash plan_executor.sh
```

El menú lista los proyectos de `workspace/`, ejecuta sus pasos y genera
`Result/Run_N/` con logs, CSV y reporte. Un proyecto mínimo:

```
workspace/<TK>/
  Plan.yml        # pasos: servidor, base, scripts, tipo de consulta
  Scripts/        # .sql a ejecutar
  Result/         # salida generada (Run_1, Run_2, ...)
```

Las plantillas de `Templates/` sirven de base para proyectos nuevos.

## Autenticación y MFA

No requiere Azure CLI: si no hay sesión de `az login`, cae a login
interactivo con MFA (navegador o device code) usando `azure-identity`.
La primera sesión se guarda cifrada (vía `msal-extensions`) y se reutiliza
en siguientes ejecuciones, como el SSMS.

Formas de elegir el método:

- Menú principal → opción `E` (Conexión / Login): modo, tenant e
  "Iniciar sesión ahora". El título muestra la forma activa y se recuerda
  en `.env.auth` entre sesiones.
- `Run-Portable.cmd`: lo pide la primera vez.
- Variable `PLANEXECUTOR_AUTH`: `auto` (defecto: CLI → navegador →
  device), `cli`, `browser` o `device`.

Si el login dice que la cuenta no existe en el inquilino, fija el tenant:

```powershell
az login --tenant "<Directory ID>"
$env:PLANEXECUTOR_TENANT_ID = "<Directory ID>"
```

## Estructura

```
src/main.py                  # menú / orquestación de pasos
setup-portable.ps1           # setup portable Windows sin admin
Run-Portable.ps1/.cmd        # launcher portable (mini-menú)
src/GenertateCSVv1_PRD.py    # ejecución SQL, CSV y reportes
src/BD_SQL_Executor.py       # compatibilidad de import
src/platform_compat.py       # utilidades multiplataforma (solo stdlib)
src/ssl_preload.py           # preload OpenSSL en macOS (solo stdlib)
tools/check_odbc.py          # pre-chequeo de driver ODBC
tools/diagnose_connect.py    # diagnóstico lado a lado de conexión
Scripts/                     # utilidades .sh
Test/                        # pruebas unittest stdlib (python Test/test_*.py)
Docs/                        # documentación de implementación
```

## Variables de entorno

| Variable | Efecto |
|---|---|
| `SQL_ODBC_DRIVER` | Driver ODBC a usar (defecto: `ODBC Driver 18 for SQL Server`) |
| `PLANEXECUTOR_AUTH` | `auto`, `cli`, `browser` o `device` (ver Autenticación y MFA) |
| `PLANEXECUTOR_TENANT_ID` | Directory ID del tenant de Entra ID (opcional) |
| `DYLD_LIBRARY_PATH` | En macOS la fija el menú a brew `openssl@3` para el driver 18 |

## Solución de problemas

- `08001 OpenSSL library could not be loaded`: falta el driver a nivel
  sistema o su OpenSSL. Corre `python tools/check_odbc.py` y sigue sus pasos
  (no se arregla con `pip`).
- `08001 Client unable to establish connection`: el driver cargó pero no hay
  ruta al servidor (DNS, firewall de Azure, VPN/VNet). Verifícalo con
  `python tools/diagnose_connect.py [servidor] [base]`.
- `28000 / Login failed`: token Entra inválido o sin acceso; revisa
  `az account show` y los permisos sobre la base.
- `CERTIFICATE_VERIFY_FAILED` tras un proxy corporativo: el Python usa el
  almacén del SO vía `pip-system-certs` (ya en `requirements.txt`). Para la
  propia Azure CLI, exporta tu bundle corporativo con
  `REQUESTS_CA_BUNDLE=<ruta>\ca-bundle-corporate.pem`.

## Licencia

MIT — ver [LICENSE](LICENSE).

## Autor

**Dajse Cespedes Salas**
