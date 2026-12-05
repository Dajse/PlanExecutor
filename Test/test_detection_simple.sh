#!/bin/bash

# Script de prueba simple para verificar solo la detección de procesos
echo "🔍 PRUEBA SIMPLE - Detección de procesos concurrentes"
echo "===================================================="
echo ""

# Simular un proceso largo en background
echo "1️⃣ Iniciando proceso simulado..."
python -c "
import time
print('🚀 Proceso de prueba iniciado')
for i in range(30):
    print(f'⏳ Ejecutando operación {i+1}/30...')
    time.sleep(1)
print('✅ Proceso de prueba completado')
" &

TEST_PID=$!
echo "   PID del proceso de prueba: $TEST_PID"
echo ""

# Esperar un momento para que el proceso se establezca
sleep 2

echo "2️⃣ Verificando detección automática del sistema..."
echo "   Ejecutando: python src/main.py --plan workspace/EJEMPLO-00000/Plan.yml"
echo ""

# Ejecutar el plan principal (que debería detectar el proceso concurrente)
python src/main.py --plan workspace/EJEMPLO-00000/Plan.yml

echo ""
echo "3️⃣ Terminando proceso de prueba..."
kill $TEST_PID 2>/dev/null
wait $TEST_PID 2>/dev/null
echo "   ✅ Proceso de prueba terminado"

echo ""
echo "✅ PRUEBA COMPLETADA"
echo "   Revisa si se mostró la advertencia de procesos concurrentes"