# 📋 RESUMEN DE CAMBIOS - Estructura Run_X

## 🎯 Cambio Principal

### ANTES (Estructura Antigua)
```
Result/
├── Paso1/
│   ├── Fuente/
│   └── Resultados...
└── Paso2/
    ├── Fuente/
    └── Resultados...
```

### DESPUÉS (Nueva Estructura con Run_X)
```
Result/
├── Run_1/
│   ├── Paso1/
│   │   ├── Fuente/
│   │   └── Resultados...
│   └── Paso2/
│       ├── Fuente/
│       └── Resultados...
├── Run_2/
│   ├── Paso1/
│   │   ├── Fuente/
│   │   └── Resultados...
│   └── Paso2/
│       ├── Fuente/
│       └── Resultados...
└── Run_N/
    └── ...
```

## 🔧 Cambios en el Código

### 1. Nueva Variable Global (línea 38)
```python
current_run_dir = ""  # Directorio del Run actual (Run_1, Run_2, etc.)
```

### 2. Nueva Función (línea 327-351)
```python
def detectar_siguiente_run_number(result_dir):
    """Detecta el siguiente número de Run disponible"""
    # Busca directorios Run_X en result_dir
    # Retorna el número siguiente
```

### 3. Función Modificada: `crear_carpeta_result()` (línea 307-325)
```python
def crear_carpeta_result():
    global current_run_dir
    # ... crear Result/
    run_number = detectar_siguiente_run_number(carpeta_result)
    current_run_dir = os.path.join(carpeta_result, f'Run_{run_number}')
    os.makedirs(current_run_dir, exist_ok=True)
    return current_run_dir
```

### 4. Funciones Actualizadas para usar `current_run_dir`

#### `get_consolidated_report_path()` (línea 365)
```python
# ANTES: os.path.join(base_dir, f"reporte_...")
# AHORA: os.path.join(current_run_dir, f"reporte_...")
report_dir = current_run_dir if current_run_dir else base_dir
```

#### `generate_markdown_report()` (línea 416)
```python
# ANTES: result_dir = os.path.join(workspace, 'Result')
# AHORA: result_dir = current_run_dir if current_run_dir else os.path.join(workspace, 'Result')
```

#### `procesar_paso()` - Creación de carpeta (línea 744)
```python
# ANTES: result_dir = os.path.join(workspace, 'Result', paso)
# AHORA: result_dir = os.path.join(current_run_dir, paso)
```

#### `procesar_paso()` - Copia de fuentes (línea 1095)
```python
# ANTES: fuente_dir = os.path.join(workspace, "Result", paso, "Fuente")
# AHORA: fuente_dir = os.path.join(current_run_dir, paso, "Fuente")
```

#### `procesar_paso()` - Ejecución de scripts (línea 1126)
```python
# ANTES: result_dir=os.path.join(workspace, "Result", paso)
# AHORA: result_dir=os.path.join(current_run_dir, paso)
```

### 5. Inicialización en `main()` (línea 1360-1365)
```python
for ruta_archivo in planes:
    if ruta_archivo:
        global execution_details, current_run_dir
        execution_details = {}
        current_run_dir = ""  # Reset para nuevo plan
        
        # ... luego se llama a crear_carpeta_result()
```

## 📊 Flujo de Ejecución

```
1. Usuario ejecuta main.py
   ↓
2. Se llama a crear_carpeta_result()
   ↓
3. Sistema detecta Run existentes en Result/
   ↓
4. Calcula siguiente número (ej: Run_3)
   ↓
5. Crea Result/Run_3/ automáticamente
   ↓
6. current_run_dir = "Result/Run_3"
   ↓
7. Todos los pasos se crean dentro de Run_3/
   ├── Run_3/Paso1/Fuente/...
   ├── Run_3/Paso2/Fuente/...
   └── ...
   ↓
8. Reportes se guardan en Run_3/
   ├── reporte_ejecucion_TIMESTAMP.csv
   └── reporte_ejecucion_TIMESTAMP.md
```

## ✅ Validación Realizada

Todos los cambios fueron validados con:
- ✅ Verificación de sintaxis Python
- ✅ Test de lógica de detección de Run números
- ✅ Test de creación de estructura Run_1, Run_2, Run_3

## 📝 Archivos Modificados

- **`src/main.py`** - Modificado con todos los cambios anteriores

## 🆕 Archivos Creados

- **`test_run_structure.py`** - Script de validación
- **`GUIA_RUN_STRUCTURE.md`** - Documentación completa
- **`RESUMEN_CAMBIOS.md`** - Este archivo

## 🚀 Cómo Usar

### Primera Ejecución
```bash
cd /workspace/path
python src/main.py --plan workspace/EJEMPLO-00000/Plan.yml
# Crea: Result/Run_1/Paso1/, Result/Run_1/Paso2/, ...
```

### Segunda Ejecución
```bash
python src/main.py --plan workspace/EJEMPLO-00000/Plan.yml
# Crea: Result/Run_2/Paso1/, Result/Run_2/Paso2/, ...
```

### Ver Todas las Ejecuciones
```bash
ls -la Result/
# Muestra: Run_1/, Run_2/, Run_3/, etc.
```

## 🔍 Verificar Funcionamiento

```bash
# Ejecutar test
python test_run_structure.py

# Esperado:
# ✅ Prueba 1: Primera ejecución (sin carpetas previas) - PASS
# ✅ Prueba 2: Segunda ejecución (Run_1 ya existe) - PASS
# ✅ Prueba 3: Tercera ejecución (Run_1 y Run_2 ya existen) - PASS
```

## 💡 Ventajas

1. **Organización**: Cada ejecución es clara y separada
2. **Historial**: Se conservan todas las ejecuciones anteriores
3. **Trazabilidad**: Fácil identificar qué cambió entre ejecuciones
4. **Escalabilidad**: Sin límite de ejecuciones
5. **Automático**: No requiere configuración manual

---

**Estado**: ✅ COMPLETADO Y VALIDADO
**Fecha**: 2026-07-15
**Versión**: 1.0
