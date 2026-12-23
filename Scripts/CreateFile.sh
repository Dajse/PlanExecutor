#!/bin/bash

# Recibe parámetro
if [ -z "$1" ]; then
  echo "Error: Debes proporcionar un nombre como parámetro."
  exit 1
fi

# Nombre de la carpeta a crear
CARPETA="$1"
WORKSPACE_DIR="workspace"
PLAN_ORIGEN="Templates/PlanSQL/Certi/NNNN/Plan.yml"
PLAN_DESTINO="$WORKSPACE_DIR/$CARPETA/Plan.yml"


SQUAD="$2"
SOLICITANTE="$3"
DESCRIPCION="$4"

if [  "$SQUAD" ] ; then
  echo $SQUAD
fi

if [  "$SOLICITANTE" ] ; then
  echo $SOLICITANTE
fi

if [  "$DESCRIPCION" ] ; then
  echo $DESCRIPCION
fi


# Crea la carpeta workspace si no existe
if [ ! -d "$WORKSPACE_DIR" ]; then
  echo "Creando carpeta workspace..."
  mkdir -p "$WORKSPACE_DIR"
fi

# Crea la carpeta con el nombre del parámetro dentro de /workspace
if [ ! -d "$WORKSPACE_DIR/$CARPETA" ]; then
  echo "Creando carpeta $CARPETA dentro de $WORKSPACE_DIR..."
  mkdir -p "$WORKSPACE_DIR/$CARPETA"
  mkdir -p "$WORKSPACE_DIR/$CARPETA/Scripts"
else
  echo "La carpeta $CARPETA ya existe en $WORKSPACE_DIR."
fi

# Copia el plan dentro de la carpeta creada
if [ -f "$PLAN_ORIGEN" ]; then
  echo "Copiando plan desde $PLAN_ORIGEN a $PLAN_DESTINO..."
  cp "$PLAN_ORIGEN" "$PLAN_DESTINO"
  echo "Plan copiado exitosamente."
  # Reemplazar dentro del archivo Plan.yml VB-XXXX por $CARPETA
  # portable: -i.bak funciona en GNU (Linux/Git Bash) y BSD (macOS); luego se borra el .bak
  sed -i.bak "s|VB-XXXX|$CARPETA|g" "$PLAN_DESTINO"
  rm -f "$PLAN_DESTINO.bak"
  sed -i.bak "s|Squad - Solicitante - Descrip|$SQUAD - $SOLICITANTE - $DESCRIPCION|g" "$PLAN_DESTINO"
  rm -f "$PLAN_DESTINO.bak"
  echo "Reemplazo de VB-XXXX por $CARPETA y de la descripción realizado en $PLAN_DESTINO."
else
  echo "Error: No se encontró el archivo de plan en $PLAN_ORIGEN."
  exit 1
fi