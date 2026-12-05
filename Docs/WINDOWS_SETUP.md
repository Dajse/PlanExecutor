# Guía Windows — Plan Executor 2.0

## Requisitos

1. **Python 3.10+** desde [python.org](https://www.python.org/downloads/) (marcar
   "Add python.exe to PATH" en el instalador).
2. **ODBC Driver 18 for SQL Server** (instalador de Microsoft).
3. **Azure CLI** (`az login` antes de ejecutar; el token se obtiene de la CLI).
4. Dependencias Python (desde la raíz del repo, en PowerShell):
   `powershell -ExecutionPolicy Bypass -File setup.ps1`
   (crea `myenv3.12`, instala `requirements.txt` y corre el pre-chequeo ODBC).
5. Opcional: **Git for Windows** (incluye Git Bash) si algún paso `shell` usa
   `bash`/`zsh`, o si quieres usar `plan_executor.sh` y los `tools/*.sh`.

## Ejecución

```bat
cd C:\ruta\PlanExecutor\src
python main.py --plan workspace\VB-XXXX
```

o con auto:

```bat
python main.py --plan workspace\VB-XXXX --auto
```

## Pasos `shell` en Windows

El campo `Shell` del `Plan.yml` ahora acepta:

| `Shell` | Qué ejecuta |
|---|---|
| `powershell` / `pwsh` | `powershell -NoProfile -ExecutionPolicy Bypass -File script.ps1 ...` |
| `cmd` | `cmd /d /c script.bat ...` (también automático para `.bat`/`.cmd`) |
| `bash` / `zsh` / `sh` | Requiere Git Bash en el `PATH`; un `.ps1` con estos shells resuelve a PowerShell |

Ejemplo:

```yaml
- Script: deploy.ps1
  Shell: powershell
  Argumentos: "{workspace}"
```

## Variables de entorno

| Variable | Uso |
|---|---|
| `SQL_ODBC_DRIVER` | Nombre del driver ODBC si no es `ODBC Driver 18 for SQL Server` |

## Notas

- Los scripts `plan_executor.sh` y `tools/*.sh` siguen siendo Bash: en Windows
  se usan desde Git Bash.
- La detección de procesos concurrentes usa `psutil` si está instalado
  (`pip install psutil`); si no, aproxima con `tasklist`.
