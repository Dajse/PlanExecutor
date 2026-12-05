#!/bin/bash
# Limpia carpetas de trabajo locales (workspace, results, result).
# Uso: bash LimpiarCarpetasFull.sh [--si]
# Sin --si pide confirmación. Nunca sigue enlaces ni sube de nivel:
# solo borra el CONTENIDO de esas tres carpetas del repo.

set -u

for dir in workspace results result; do
    if [ ! -d "$dir" ]; then
        echo "Omitido: no existe ./$dir"
        continue
    fi
    if [ -L "$dir" ]; then
        echo "Omitido: ./$dir es un enlace simbólico (no se toca)."
        continue
    fi
    if [ -z "$(ls -A -- "$dir" 2>/dev/null)" ]; then
        echo "Vacío: ./$dir"
        continue
    fi
    if [ "${1:-}" != "--si" ]; then
        read -p "¿Borrar el contenido de ./$dir? (escriba 'SI'): " confirm
        if [ "$confirm" != "SI" ]; then
            echo "Omitido: ./$dir"
            continue
        fi
    fi
    rm -rf -- "$dir"/* && echo "Limpio: ./$dir"
done
