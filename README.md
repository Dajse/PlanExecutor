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

## Estructura

```
src/main.py                  # menú / orquestación de pasos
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

## Licencia

MIT — ver [LICENSE](LICENSE).

## Autor

**Dajse Cespedes Salas**
