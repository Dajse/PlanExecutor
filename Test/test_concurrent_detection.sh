#!/bin/bash

# Script de prueba para verificar la detección de procesos concurrentes
# Este script simula múltiples ejecuciones concurrentes para probar las mejoras

echo "🧪 SCRIPT DE PRUEBA - Verificación de procesos concurrentes" 
echo "============================================================"
echo ""

# Función para simular un proceso de Plan Executor
simulate_process() {
    local duration=$1
    local name=$2
    
    echo "🚀 Iniciando proceso simulado '$name' durante $duration segundos..."
    python -c "
import time
import sys
print(f'Proceso $name iniciado (PID: {$$})')
for i in range($duration):
    print(f'$name: Ejecutando... {i+1}/$duration')
    time.sleep(1)
print(f'Proceso $name completado')
" &
    
    echo "   PID del proceso '$name': $!"
    return 0
}

echo "1️⃣ Probando detección básica sin procesos concurrentes..."
python src/main.py --plan workspace/EJEMPLO-00000/Plan.yml 2>/dev/null &
test_pid=$!
echo "   Proceso de prueba iniciado (PID: $test_pid)"
sleep 2
kill $test_pid 2>/dev/null
wait $test_pid 2>/dev/null
echo "   ✅ Proceso de prueba terminado"
echo ""

echo "2️⃣ Simulando múltiples procesos concurrentes..."
simulate_process 10 "Proceso_A"
sleep 1
simulate_process 8 "Proceso_B" 
sleep 1

echo ""
echo "3️⃣ Probando detección con procesos activos..."
echo "   Verificando detección manual de procesos..."

# Verificar si hay procesos activos
active_processes=$(pgrep -f "python.*main.py" 2>/dev/null | wc -l | tr -d ' ')
if [ "$active_processes" -gt 0 ]; then
    echo "   ✅ Detectados $active_processes procesos activos"
    echo "   📋 Listando procesos:"
    ps aux | grep "python.*main.py" | grep -v grep || echo "   (No se pudieron listar los detalles)"
else
    echo "   ℹ️  No hay procesos de Plan Executor activos"
fi

echo ""
echo "   💡 NOTA: Para probar el menú interactivo manualmente, ejecuta:"
echo "      ./menu_proyectos.sh"
echo "   (Durante la ejecución de los procesos simulados arriba)"

echo ""
echo "4️⃣ Esperando a que terminen todos los procesos simulados..."
wait

echo ""
echo "✅ PRUEBA COMPLETADA"
echo "   Revisa si se mostraron correctamente las advertencias de procesos concurrentes"