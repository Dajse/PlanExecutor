#!/bin/bash
# EJEMPLO genérico: adapta los nombres a tu propio keychain.
# Uso:
# source SetCnnStrServiceBus_EJEMPLO.sh
# o también puedes usar:
#. SetCnnStrServiceBus_EJEMPLO.sh

# Función para verificar si el script se está ejecutando con source
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    echo "Error: Este script debe ejecutarse con 'source' o '.'"
    echo "Uso: source ${0}"
    echo "   o: . ${0}"
    exit 1
fi

# Obtener el valor del keychain y exportarlo como CONNECTION_STR
# Reemplaza TU_CUENTA y TU_SERVICIO por los valores de tu propio keychain.
export CONNECTION_STR=$(security find-generic-password -a "TU_CUENTA" -s "TU-ServicioBus-PROD:ejemplo" -w)

# Verificar que se obtuvo el valor
if [ $? -eq 0 ]; then
    echo "CONNECTION_STR exportado exitosamente en la sesión actual"
    echo "Valor: ${CONNECTION_STR:0:35}..."
else
    echo "Error al obtener el valor del keychain"
    return 1
fi