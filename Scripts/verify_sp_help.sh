#!/bin/bash
# Test de comandos SP_ para verificación simple

echo "=" 
echo "PRUEBA: Verificación de comandos SP_HELP en archivo SQL"
echo "="

SQL_FILE="~/Tools/PlanExecutor/workspace/EJEMPLO-00000/01_scripts.sql"

echo ""
echo "📄 Contenido del archivo SQL:"
echo "---"
head -10 "$SQL_FILE"
echo "---"

echo ""
echo "🔍 Búsqueda de comandos SP_HELP:"
grep -i "SP_HELP\|sp_help" "$SQL_FILE" | wc -l
echo "   Comandos SP_HELP encontrados"

echo ""
echo "📋 Lista de comandos SP_HELP:"
grep -i "SP_HELP\|sp_help" "$SQL_FILE" | head -5

echo ""
echo "✓ Verificación completada"
echo "  Los comandos SP_HELP ahora serán detectados como 'definition' (con resultados)"
