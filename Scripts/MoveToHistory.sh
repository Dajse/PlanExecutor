#!/bin/bash
# Archiva el proyecto en un ZIP dentro de History/.
# Portable: macOS, Linux y Windows (Git Bash).
# Usa `zip` si existe; si no, comprime con python (disponible en el
# entorno portable y normalmente en macOS/Linux).

fecha=$(date +"%Y%m%d")
nombre="${fecha}_TK"

# si el $1 tiene contenido entonces se le asigna a nombre
if [ -n "$1" ]; then
    nombre="$1_${fecha}"
    plan_folder="workspace/$1"
else
    # Buscar la carpeta que contiene Plan.yml dentro de workspace
    plan_folder=$(find workspace -type f -name "Plan.yml" -exec dirname {} \; | head -n 1)
fi

if [ -z "$plan_folder" ]; then
    echo "No se encontró ninguna carpeta con Plan.yml en workspace."
    exit 1
fi

# Extraer el valor de TK de la primera línea del Plan.yml
tk=$(grep -m 1 '^TK:' "$plan_folder/Plan.yml" | awk '{print $2}')

# si el $1 tiene contenido entonces se le asigna a nombre, si no usa el TK extraído
if [ -n "$1" ]; then
    nombre="$1_${fecha}"
elif [ -n "$tk" ]; then
    nombre="${tk}_${fecha}"
fi

echo "Nombre del archivo ZIP: ${nombre}-Result.zip"
echo "TK extraído: $tk"
# Crear la carpeta History si no existe
mkdir -p History
zip_file="History/${nombre}-Result.zip"
# Eliminar el archivo ZIP si ya existe
if [ -f "$zip_file" ]; then
    rm "$zip_file"
fi

# Crear el ZIP excluyendo .DS_Store, __MACOSX y archivos/carpetas ocultas
zip_ok=0
if command -v zip >/dev/null 2>&1; then
    if zip -r "$zip_file" "$plan_folder" -x "*.DS_Store" -x "__MACOSX" -x ".*/.*"; then
        zip_ok=1
    fi
else
    py_bin=""
    # Se prueba que el intérprete funcione: en Windows el `python3` del PATH
    # puede ser el acceso directo a Microsoft Store, que falla al ejecutarse.
    for cand in python3 python; do
        if command -v "$cand" >/dev/null 2>&1 && "$cand" -c "import zipfile" >/dev/null 2>&1; then
            py_bin="$cand"
            break
        fi
    done
    if [ -n "$py_bin" ]; then
        if "$py_bin" - "$zip_file" "$plan_folder" <<'PYEOF'; then
import os
import sys
import zipfile
zip_path, src = sys.argv[1], sys.argv[2]
skip_names = {'__MACOSX', '.DS_Store'}
def excluded(rel):
    for part in rel.replace(os.sep, '/').split('/'):
        if part in skip_names or part.startswith('.'):
            return True
    return False
base = os.path.dirname(src)
with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs
                   if not excluded(os.path.relpath(os.path.join(root, d), base))]
        for f in files:
            full = os.path.join(root, f)
            arc = os.path.normpath(full).replace(os.sep, '/')
            if excluded(os.path.relpath(full, base)):
                continue
            zf.write(full, arc)
PYEOF
            zip_ok=1
        fi
    fi
fi

# Respaldo con el compresor nativo de Windows (PowerShell/.NET),
# para Git Bash sin `zip` y sin un python funcional.
if [ "$zip_ok" -ne 1 ]; then
    case "$(uname -s)" in
        MINGW*|MSYS*|CYGWIN*)
            ps_bin=""
            if command -v powershell.exe >/dev/null 2>&1; then
                ps_bin="powershell.exe"
            elif command -v powershell >/dev/null 2>&1; then
                ps_bin="powershell"
            fi
            if [ -n "$ps_bin" ]; then
                if "$ps_bin" -NoProfile -NonInteractive -Command \
                    "\$ErrorActionPreference='Stop'; Add-Type -AssemblyName System.IO.Compression.FileSystem; \$base=(Get-Location).Path; \$z=[System.IO.Compression.ZipFile]::Open('$zip_file','Create'); try { Get-ChildItem -LiteralPath '$plan_folder' -Recurse -File -Force | ForEach-Object { \$rel=\$_.FullName.Substring(\$base.Length+1).Replace('\','/'); if (\$_.Name -ne '.DS_Store' -and \$rel -notmatch '(^|/)\.' -and \$_.FullName -notmatch '__MACOSX') { [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(\$z,\$_.FullName,\$rel) | Out-Null } } } finally { \$z.Dispose() }"; then
                    zip_ok=1
                fi
            fi
            ;;
    esac
fi

# Verificar que el ZIP se creó correctamente
if [ "$zip_ok" -ne 1 ] || [ ! -f "$zip_file" ]; then
    echo "Error: no se pudo crear el archivo ZIP (sin zip, sin python funcional y sin PowerShell, o falló la compresión)." >&2
    exit 1
fi

echo "ZIP creado: $zip_file"

# Abrir la carpeta History (best-effort portable; no afecta el resultado)
case "$(uname -s)" in
    Darwin)
        open "$PWD/History" >/dev/null 2>&1 || true
        ;;
    MINGW*|MSYS*|CYGWIN*)
        if command -v explorer >/dev/null 2>&1; then
            explorer "History" >/dev/null 2>&1 || true
        fi
        ;;
    *)
        if command -v xdg-open >/dev/null 2>&1; then
            xdg-open "History" >/dev/null 2>&1 || true
        fi
        ;;
esac

exit 0
