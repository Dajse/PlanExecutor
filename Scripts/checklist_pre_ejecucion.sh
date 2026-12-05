#!/bin/bash
# CHECKLIST DE VERIFICACIÓN PRE-EJECUCIÓN
# Verificar que todo está configurado correctamente antes de ejecutar SP_HELP

echo "╔════════════════════════════════════════════════════════════════╗"
echo "║   CHECKLIST DE VERIFICACIÓN - IMPLEMENTACIÓN SP_HELP           ║"
echo "║   Servidor: ejemplosql-cert01 | Base: ejemplodb-cert01            ║"
echo "║   Ambiente: CERTIFICACION                                      ║"
echo "╚════════════════════════════════════════════════════════════════╝"
echo ""

# Raíz del repo (este script vive en Scripts/)
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_ROOT" || exit 1

# Color codes
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

check_status=0

# 1. Verificar que el archivo SQL existe
echo "1️⃣  Verificando archivo SQL..."
if [ -f "workspace/EJEMPLO-00000/01_scripts.sql" ]; then
    echo -e "${GREEN}✅ PASS:${NC} Archivo workspace/EJEMPLO-00000/01_scripts.sql encontrado"
else
    echo -e "${RED}❌ FAIL:${NC} Archivo workspace/EJEMPLO-00000/01_scripts.sql NO ENCONTRADO"
    check_status=1
fi
echo ""

# 2. Verificar contenido SP_HELP
echo "2️⃣  Verificando comandos SP_HELP en archivo..."
sp_help_count=$(grep -ic "SP_HELP\|sp_help" workspace/EJEMPLO-00000/01_scripts.sql)
if [ "$sp_help_count" -gt 0 ]; then
    echo -e "${GREEN}✅ PASS:${NC} $sp_help_count comandos SP_HELP encontrados"
else
    echo -e "${RED}❌ FAIL:${NC} NO se encontraron comandos SP_HELP"
    check_status=1
fi
echo ""

# 3. Verificar que el código modificado está en lugar
echo "3️⃣  Verificando código modificado en GenertateCSVv1_PRD.py..."
if grep -q "keywords_with_results" src/GenertateCSVv1_PRD.py; then
    echo -e "${GREEN}✅ PASS:${NC} keywords_with_results lista implementada"
else
    echo -e "${RED}❌ FAIL:${NC} keywords_with_results NO ENCONTRADA"
    check_status=1
fi
echo ""

# 4. Verificar que definition_patterns fue expandido
echo "4️⃣  Verificando patrones de definición expandidos..."
if grep -qF 'SP_HELP\s' src/GenertateCSVv1_PRD.py; then
    echo -e "${GREEN}✅ PASS:${NC} sp_help patrón detectado"
else
    echo -e "${RED}❌ FAIL:${NC} sp_help patrón NO ENCONTRADO"
    check_status=1
fi
echo ""

# 5. Verificar validación prioritaria
echo "5️⃣  Verificando validación prioritaria de comandos..."
if grep -q "COMANDO CON RESULTADOS detectado" src/GenertateCSVv1_PRD.py; then
    echo -e "${GREEN}✅ PASS:${NC} Validación prioritaria implementada"
else
    echo -e "${RED}❌ FAIL:${NC} Validación prioritaria NO ENCONTRADA"
    check_status=1
fi
echo ""

# 6. Verificar regex división de statements actualizado
echo "6️⃣  Verificando regex para división de statements..."
if grep -q "SP_\|XP_\|DBCC" src/GenertateCSVv1_PRD.py; then
    echo -e "${GREEN}✅ PASS:${NC} Regex para SP_/XP_/DBCC actualizado"
else
    echo -e "${RED}❌ FAIL:${NC} Regex para SP_/XP_/DBCC NO ACTUALIZADO"
    check_status=1
fi
echo ""

# 7. Verificar que el environment virtual existe
echo "7️⃣  Verificando environment virtual..."
if [ -d "myenv3.12" ]; then
    echo -e "${GREEN}✅ PASS:${NC} Environment virtual myenv3.12 encontrado"
else
    echo -e "${RED}❌ FAIL:${NC} Environment virtual myenv3.12 NO ENCONTRADO"
    check_status=1
fi
echo ""

# 8. Verificar dependencias clave
echo "8️⃣  Verificando dependencias (pandas, pyodbc, chardet)..."
VENV_PY="python3"
[ -x "myenv3.12/bin/python" ] && VENV_PY="myenv3.12/bin/python"
python_check=$($VENV_PY -c "import pandas, pyodbc, chardet; print('OK')" 2>&1)
if [ "$python_check" = "OK" ]; then
    echo -e "${GREEN}✅ PASS:${NC} Todas las dependencias están disponibles"
else
    echo -e "${YELLOW}⚠️  WARNING:${NC} Algunas dependencias podrían necesitar instalación"
    echo "   Instale con: pip install pandas pyodbc chardet"
fi
echo ""

# 9. Verificar documentación
echo "9️⃣  Verificando documentación generada..."
doc_count=0
[ -f "Docs/IMPLEMENTACION_SP_HELP.md" ] && ((doc_count++))
[ -f "Docs/COMANDOS_SOPORTADOS.md" ] && ((doc_count++))
[ -f "Docs/RESUMEN_IMPLEMENTACION.md" ] && ((doc_count++))
[ -f "$(dirname "$0")/verify_sp_help.sh" ] && ((doc_count++))

if [ "$doc_count" -eq 4 ]; then
    echo -e "${GREEN}✅ PASS:${NC} Todos los archivos de documentación creados"
else
    echo -e "${YELLOW}⚠️  WARNING:${NC} Solo $doc_count de 4 archivos de documentación encontrados"
fi
echo ""

# Resultado final
echo "╔════════════════════════════════════════════════════════════════╗"
if [ $check_status -eq 0 ]; then
    echo -e "║ ${GREEN}✅ VERIFICACIÓN COMPLETADA - LISTO PARA EJECUTAR${NC}             ║"
else
    echo -e "║ ${RED}❌ VERIFICACIÓN FALLIDA - REVISAR ERRORES ARRIBA${NC}            ║"
fi
echo "╚════════════════════════════════════════════════════════════════╝"
echo ""

# Instrucciones de ejecución
echo "📋 PRÓXIMOS PASOS:"
echo ""
echo "1. Activar environment virtual:"
echo "   source myenv3.12/bin/activate"
echo ""
echo "2. Ejecutar el script SQL:"
echo "   python src/GenertateCSVv1_PRD.py \\"
echo "       --server ejemplosql-cert01 \\"
echo "       --database ejemplodb-cert01 \\"
echo "       --sql_file workspace/EJEMPLO-00000/01_scripts.sql \\"
echo "       --result_dir Result/EJEMPLO-00000"
echo ""
echo "3. Verificar resultados en: Result/EJEMPLO-00000/"
echo ""

exit $check_status
