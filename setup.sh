#!/usr/bin/env bash
# Setup inicial de Plan Executor 2.0 (macOS / Linux / Git Bash en Windows).
# Crea el entorno virtual, lo activa e instala las dependencias.
set -e

cd "$(dirname "$0")"

python3 -m venv myenv3.12
# Activación portable: en Windows (Git Bash) el venv usa Scripts/, no bin/
if [ -f "myenv3.12/Scripts/activate" ]; then
    # shellcheck disable=SC1091
    source myenv3.12/Scripts/activate
    ACTIVATE_CMD="source myenv3.12/Scripts/activate"
else
    # shellcheck disable=SC1091
    source myenv3.12/bin/activate
    ACTIVATE_CMD="source myenv3.12/bin/activate"
fi
pip install -r requirements.txt

# OpenSSL para el driver ODBC (macOS): misma receta que menu_proyectos.sh
# y SQLPlanLab/launch.sh; el chequeo hijo la hereda.
if [ "$(uname)" = "Darwin" ]; then
    if [ -d "/opt/homebrew/opt/openssl@3/lib" ]; then
        export DYLD_LIBRARY_PATH="/opt/homebrew/opt/openssl@3/lib${DYLD_LIBRARY_PATH:+:$DYLD_LIBRARY_PATH}"
    elif [ -d "/usr/local/opt/openssl@3/lib" ]; then
        export DYLD_LIBRARY_PATH="/usr/local/opt/openssl@3/lib${DYLD_LIBRARY_PATH:+:$DYLD_LIBRARY_PATH}"
    fi
fi

# Pre-chequeo ODBC (no fatal: el driver se instala con admin, fuera de pip)
python tools/check_odbc.py || echo "⚠️ Revisa el diagnóstico ODBC de arriba antes de ejecutar."

echo "✅ Entorno listo. Actívalo con: $ACTIVATE_CMD"
