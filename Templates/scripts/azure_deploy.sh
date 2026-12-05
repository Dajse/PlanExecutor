#!/bin/bash

# Script de ejemplo para Azure CLI
# Uso: azure_deploy.sh --resource-group <grupo> --env <ambiente>

set -e  # Salir en caso de error

# Variables por defecto
RESOURCE_GROUP=""
ENVIRONMENT=""
SUBSCRIPTION=""

# Parsear argumentos
while [[ $# -gt 0 ]]; do
  case $1 in
    --resource-group)
      RESOURCE_GROUP="$2"
      shift 2
      ;;
    --env)
      ENVIRONMENT="$2"
      shift 2
      ;;
    --subscription)
      SUBSCRIPTION="$2"
      shift 2
      ;;
    -h|--help)
      echo "Uso: $0 --resource-group <grupo> --env <ambiente> [--subscription <id>]"
      exit 0
      ;;
    *)
      echo "Argumento desconocido: $1"
      exit 1
      ;;
  esac
done

# Validar argumentos obligatorios
if [ -z "$RESOURCE_GROUP" ] || [ -z "$ENVIRONMENT" ]; then
    echo "Error: --resource-group y --env son obligatorios"
    echo "Uso: $0 --resource-group <grupo> --env <ambiente>"
    exit 1
fi

echo "🚀 Iniciando despliegue Azure..."
echo "📋 Resource Group: $RESOURCE_GROUP"
echo "🌍 Ambiente: $ENVIRONMENT"

# Configurar suscripción si se proporciona
if [ ! -z "$SUBSCRIPTION" ]; then
    echo "🔧 Configurando suscripción: $SUBSCRIPTION"
    az account set --subscription "$SUBSCRIPTION"
fi

# Verificar login
echo "🔐 Verificando autenticación Azure..."
if ! az account show >/dev/null 2>&1; then
    echo "❌ No autenticado en Azure. Ejecuta: az login"
    exit 1
fi

# Mostrar cuenta actual
CURRENT_ACCOUNT=$(az account show --query "name" -o tsv)
echo "✅ Conectado como: $CURRENT_ACCOUNT"

# Crear resource group si no existe
echo "📁 Verificando Resource Group..."
if ! az group show --name "$RESOURCE_GROUP" >/dev/null 2>&1; then
    echo "📁 Creando Resource Group: $RESOURCE_GROUP"
    az group create --name "$RESOURCE_GROUP" --location "East US"
else
    echo "✅ Resource Group existe: $RESOURCE_GROUP"
fi

# Ejemplo: Listar recursos en el grupo
echo "📊 Recursos en el grupo:"
az resource list --resource-group "$RESOURCE_GROUP" --output table

echo "✅ Script completado exitosamente"