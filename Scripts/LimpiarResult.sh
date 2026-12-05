#!/bin/bash

# Limpiar resultados de un proyecto específico
# Uso: bash LimpiarResult.sh <nombre_proyecto>

if [ $# -eq 0 ]; then
    echo "Error: Debe proporcionar el nombre del proyecto."
    echo "Uso: bash $0 <nombre_proyecto>"
    exit 1
fi

PROJECT_NAME="$1"

# Validar: solo nombres simples, sin rutas (evita `..`, `/`, absolutos o vacío)
if [[ ! "$PROJECT_NAME" =~ ^[a-zA-Z0-9_-]+$ ]]; then
    echo "Error: nombre de proyecto inválido. Use solo letras, números, guiones (-) y guiones bajos (_)."
    exit 1
fi

RESULT_DIR="workspace/$PROJECT_NAME/Result"

if [ ! -d "workspace/$PROJECT_NAME" ]; then
    echo "Error: El proyecto '$PROJECT_NAME' no existe."
    exit 1
fi

if [ ! -d "$RESULT_DIR" ]; then
    echo "No hay carpeta Result en el proyecto '$PROJECT_NAME'."
    exit 0
fi

if [ "$(ls -A -- "$RESULT_DIR" 2>/dev/null)" ]; then
    echo "Limpiando resultados de: $PROJECT_NAME"
    rm -rf -- "$RESULT_DIR"/*
    echo "✓ Resultados eliminados"
else
    echo "No hay archivos para eliminar"
fi