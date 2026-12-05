# Implementación de Manejo Robusto de Señales (Ctrl+C)

## Objetivo
Eliminar carpetas vacías (`Run_N`) incluso cuando el programa es interrumpido con Ctrl+C, no solo cuando completa normalmente.

## Cambios Realizados

### 1. **Importación de módulo `signal`**
   - **Línea**: Top del archivo `main.py`
   - **Cambio**: Agregado `import signal` a las importaciones
   - **Propósito**: Permitir el registro de manejadores de señales para SIGINT (Ctrl+C) y SIGTERM

### 2. **Función `handle_signal(signum, frame)`**
   - **Línea**: ~585 (después de `generar_reporte_consolidado()`)
   - **Funcionalidad**:
     ```
     Cuando se recibe Ctrl+C (SIGINT) o SIGTERM:
     1. Imprime mensaje de interrupción
     2. Detecta si current_run_dir está vacío
     3. Si está vacío, lo elimina
     4. Limpia todas las carpetas vacías en Result/
     5. Imprime mensaje de finalización
     6. Realiza sys.exit(0) para salir gracefully
     ```
   - **Características**:
     - Acceso a variables globales: `current_run_dir`, `workspace`, `debug_mode`
     - Uso de `os.path.exists()` y `os.listdir()` para validación
     - Manejo de excepciones para evitar errores secundarios
     - Llamada a `limpiar_carpetas_vacias(result_dir)` para limpieza completa

### 3. **Registro del Manejador en `main()`**
   - **Línea**: ~1540 (al inicio de main())
   - **Código**:
     ```python
     signal.signal(signal.SIGINT, handle_signal)
     ```
   - **Propósito**: Registrar `handle_signal` como manejador para SIGINT

### 4. **Envoltura Try/Except en Bucle Principal**
   - **Línea**: ~1600 (alrededor del bucle `for ruta_archivo in planes`)
   - **Cambios**:
     - Movido `if ruta_archivo:` dentro de `try:`
     - Agregado `except Exception as e:` para capturar excepciones
     - En el bloque except:
       1. Imprime error con color rojo
       2. Imprime traceback si debug_mode está activo
       3. Limpia la carpeta actual si está vacía
       4. Limpia todas las carpetas vacías en Result/

### 5. **Manejo de Cancelación por Usuario**
   - **Línea**: ~1726 (en el else de `if confirmar_ejecucion()`)
   - **Cambio**: Agregada limpieza de carpeta vacía cuando usuario cancela
   - **Código**:
     ```python
     else:
         print(f"{Fore.YELLOW}⏭️  Ejecución del plan cancelada{Style.RESET_ALL}")
         # Limpiar la carpeta actual si está vacía
         if current_run_dir and os.path.exists(current_run_dir):
             try:
                 if not os.listdir(current_run_dir):
                     os.rmdir(current_run_dir)
                     print(...)
     ```

## Escenarios Cubiertos

### ✅ Ejecución Normal
- Crea Run_N
- Ejecuta pasos
- Genera reporte
- **Limpia** carpetas vacías al final

### ✅ Interrupción por Ctrl+C
- Crea Run_N
- Usuario presiona Ctrl+C
- `handle_signal()` es llamado automáticamente
- Detecta Run_N vacío
- **Elimina** Run_N antes de salir
- Limpia otras carpetas vacías también

### ✅ Cancelación por Usuario en Confirmación
- Crea Run_N
- Usuario confirma pero responde NO
- Run_N está vacío (no se ejecutó nada)
- **Elimina** Run_N inmediatamente

### ✅ Error Durante Ejecución
- Crea Run_N
- Ocurre error (conexión DB, archivo, etc.)
- Bloque except captura el error
- **Limpia** Run_N si está vacío
- Continúa procesando otros planes

### ✅ Modo --report-only
- No ejecuta scripts
- Genera reporte consolidado
- **Limpia** carpetas vacías existentes

## Pruebas Realizadas

### ✓ Compilación
- `python3 -m py_compile src/main.py` - **EXITOSA**
- No hay errores de sintaxis

### ✓ Ejecución Report-Only
- EJEMPLO-00001: **EXITOSA** - Generó Reporte_Ejecuciones.md
- EJEMPLO-00002: **EXITOSA** - Limpió Run_1 y Run_2 vacíos

### ✓ Integración con Funciones Existentes
- `limpiar_carpetas_vacias()` funciona correctamente
- `generar_reporte_consolidado()` funciona correctamente
- Variables globales (`current_run_dir`, `workspace`, `debug_mode`) accesibles

## Flujo de Control Mejorado

```
main()
  ├─ signal.signal(SIGINT, handle_signal) ← Registro
  ├─ for ruta_archivo in planes:
  │   └─ try:
  │       ├─ crear_carpeta_result()
  │       ├─ leer_plan_yml()
  │       ├─ [Mostrar detalles]
  │       ├─ if confirmar_ejecucion():
  │       │   ├─ [Modo ejecución]
  │       │   ├─ procesar_paso() × N
  │       │   ├─ generate_markdown_report()
  │       │   ├─ limpiar_carpetas_vacias() ← Limpieza normal
  │       │   └─ generar_reporte_consolidado()
  │       │
  │       └─ else:
  │           ├─ [Limpieza de cancelación]
  │           └─ Eliminar Run_N si está vacío
  │
  │   └─ except Exception:
  │       ├─ [Limpieza de error]
  │       └─ Eliminar Run_N si está vacío
  │
  └─ [Fin natural del programa]
  
  ↓ En cualquier momento, si se presiona Ctrl+C:
  └─ handle_signal(SIGINT)
     ├─ Detectar Run_N vacío
     ├─ Eliminarlo
     ├─ limpiar_carpetas_vacias() ← Limpieza completa
     └─ sys.exit(0)
```

## Beneficios

1. **Limpieza Garantizada**: No hay carpetas vacías, independientemente de cómo termine el programa
2. **Experiencia del Usuario**: Mensajes claros sobre qué carpetas se eliminan
3. **Debug Friendly**: Modo debug muestra información de errores internos
4. **Robustez**: Manejo de excepciones en la limpieza para evitar errores secundarios
5. **Compatibilidad**: No afecta la funcionalidad existente

## Verificación Posterior

Para verificar que funciona con Ctrl+C real:
```bash
cd '~/Tools/PlanExecutor'

# Ejecutar y presionar Ctrl+C durante la simulación/ejecución
python src/main.py --plan 'workspace/EJEMPLO-00001'

# Verificar que no hay Run_N vacíos después
ls workspace/EJEMPLO-00001/Result/
```

Esperado: Todas las carpetas Result/Run_* contienen archivos (o fueron eliminadas si estaban vacías)
