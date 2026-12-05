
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
# Eliminar el archivo ZIP si ya existe
if [ -f "History/${nombre}-Result.zip" ]; then
    rm "History/${nombre}-Result.zip"
fi

# recibir el parametro del nombre del zip
# zip -r "History/${nombre}-Result.zip" workspace Result -x "*.DS_Store" -x "__MACOSX" -x ".*/.*"
zip -r "History/${nombre}-Result.zip" "$plan_folder" -x "*.DS_Store" -x "__MACOSX" -x ".*/.*"

# Verificar si el comando zip se ejecutó correctamente
Open History