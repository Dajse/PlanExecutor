# 🔄 COMPARACIÓN ANTES Y DESPUÉS

## 📊 Visualización de Cambios

### Escenario: Ejecutar el Plan 3 Veces

#### ❌ ANTES (Estructura Antigua)

```
Ejecución 1:
  Result/Paso1/Fuente/...
  Result/Paso1/reporte_20261005_143022.csv
  Result/Paso2/Fuente/...
  Result/Paso2/reporte_20261005_143022.csv

Ejecución 2 (los resultados anteriores se sobrescriben o se mezclan):
  Result/Paso1/Fuente/...     ← Archivos nuevos, los viejos se pierden
  Result/Paso1/reporte_20261005_143022.csv  ← Mismo nombre, conflicto
  Result/Paso2/Fuente/...
  Result/Paso2/reporte_20261005_143022.csv

Ejecución 3:
  Result/Paso1/Fuente/...     ← Nuevamente se mezcla
  Result/Paso1/reporte_20261005_143022.csv
  Result/Paso2/Fuente/...
  Result/Paso2/reporte_20261005_143022.csv

❌ PROBLEMA:
   - No hay forma de saber cuál es cuál
   - Resultados anteriores se pierden o se mezclan
   - Imposible comparar ejecuciones
```

#### ✅ DESPUÉS (Nueva Estructura Run_X)

```
Ejecución 1:
  Result/Run_1/Paso1/Fuente/...
  Result/Run_1/Paso1/reporte_20261005_143022.csv
  Result/Run_1/Paso2/Fuente/...
  Result/Run_1/Paso2/reporte_20261005_143022.csv

Ejecución 2 (totalmente separada):
  Result/Run_2/Paso1/Fuente/...
  Result/Run_2/Paso1/reporte_20261005_150045.csv
  Result/Run_2/Paso2/Fuente/...
  Result/Run_2/Paso2/reporte_20261005_150045.csv

Ejecución 3 (también separada):
  Result/Run_3/Paso1/Fuente/...
  Result/Run_3/Paso1/reporte_20261005_152107.csv
  Result/Run_3/Paso2/Fuente/...
  Result/Run_3/Paso2/reporte_20261005_152107.csv

✅ VENTAJAS:
   - Cada ejecución está clara y separada
   - Todos los resultados se conservan
   - Fácil comparar Run_1 vs Run_2 vs Run_3
   - Historial completo de ejecuciones
```

## 📂 Estructura de Directorios

### ANTES
```
workspace/EJEMPLO-00000/
├── Plan.yml
├── Fuentes/
│   ├── script1.sql
│   ├── script2.sql
│   └── script3.sql
└── Result/
    ├── Paso1/
    │   ├── Fuente/
    │   │   ├── script1.sql
    │   │   └── script2.sql
    │   ├── output_20261005_143022.csv
    │   └── reporte_ejecucion_20261005_143022.csv
    └── Paso2/
        ├── Fuente/
        │   └── script3.sql
        ├── output_20261005_143022.csv
        └── reporte_ejecucion_20261005_143022.csv
```

### DESPUÉS
```
workspace/EJEMPLO-00000/
├── Plan.yml
├── Fuentes/
│   ├── script1.sql
│   ├── script2.sql
│   └── script3.sql
└── Result/
    ├── Run_1/
    │   ├── Paso1/
    │   │   ├── Fuente/
    │   │   │   ├── script1.sql
    │   │   │   └── script2.sql
    │   │   ├── output_20261005_143022.csv
    │   │   └── reporte_ejecucion_20261005_143022.csv
    │   └── Paso2/
    │       ├── Fuente/
    │       │   └── script3.sql
    │       ├── output_20261005_143022.csv
    │       └── reporte_ejecucion_20261005_143022.csv
    ├── Run_2/
    │   ├── Paso1/
    │   │   ├── Fuente/
    │   │   │   ├── script1.sql
    │   │   │   └── script2.sql
    │   │   ├── output_20261005_150045.csv
    │   │   └── reporte_ejecucion_20261005_150045.csv
    │   └── Paso2/
    │       ├── Fuente/
    │       │   └── script3.sql
    │       ├── output_20261005_150045.csv
    │       └── reporte_ejecucion_20261005_150045.csv
    └── Run_3/
        ├── Paso1/
        │   ├── Fuente/
        │   │   ├── script1.sql
        │   │   └── script2.sql
        │   ├── output_20261005_152107.csv
        │   └── reporte_ejecucion_20261005_152107.csv
        └── Paso2/
            ├── Fuente/
            │   └── script3.sql
            ├── output_20261005_152107.csv
            └── reporte_ejecucion_20261005_152107.csv
```

## 🎯 Casos de Uso

### Caso 1: Comparación de Resultados
```bash
# ANTES: No hay forma de comparar
# No se puede saber cuál es cuál

# DESPUÉS: Comparación clara
diff Result/Run_1/Paso1/output_*.csv Result/Run_2/Paso1/output_*.csv

# O comparar Fuentes
diff -r Result/Run_1/Paso1/Fuente/ Result/Run_2/Paso1/Fuente/
```

### Caso 2: Auditoría y Trazabilidad
```bash
# ANTES: Historia borrosa
# Los datos se pierden

# DESPUÉS: Historial completo
ls -la Result/Run_*/
# Muestra: Run_1, Run_2, Run_3, ..., Run_N
# Cada una con timestamp y datos completos
```

### Caso 3: Debugging
```bash
# ANTES: ¿Cuál fue el error? ¿En qué ejecución?
# No se sabe

# DESPUÉS: Fácil debugging
# Ver qué cambió entre Run_1 y Run_2
# Ver qué cambió entre Run_2 y Run_3
# Aislar el problema
```

### Caso 4: Documentación
```bash
# ANTES: Sin historial, imposible documentar ejecuciones

# DESPUÉS: Documentación automática
cat Result/Run_1/reporte_ejecucion_20261005_143022.md
cat Result/Run_2/reporte_ejecucion_20261005_150045.md
cat Result/Run_3/reporte_ejecucion_20261005_152107.md

# Cada reporte es un registro completo de esa ejecución
```

## 📈 Ventajas Técnicas

| Aspecto | ANTES | DESPUÉS |
|--------|-------|---------|
| **Separación** | ❌ Mezclado | ✅ Completamente separado |
| **Historial** | ❌ Se pierde | ✅ Se conserva todo |
| **Comparación** | ❌ Imposible | ✅ Trivial |
| **Auditoría** | ❌ No hay rastro | ✅ Rastro completo |
| **Escalabilidad** | ❌ Conflictos | ✅ Ilimitado |
| **Reportes** | ❌ Se sobrescriben | ✅ Únicos por Run |
| **Timestamps** | ❌ Conflictos | ✅ Ordenado por Run |

## 🔄 Transición

### Cambio en una línea
El sistema es transparente. Solo cambia donde se guardan los archivos:

```python
# ANTES
result_dir = os.path.join(workspace, "Result", paso)

# DESPUÉS
result_dir = os.path.join(current_run_dir, paso)
# donde current_run_dir = "workspace/Result/Run_X"
```

### Impacto para el usuario
- ✅ **Nulo**: El usuario no necesita hacer nada diferente
- ✅ **Automático**: El sistema crea Run_X automáticamente
- ✅ **Retrocompatible**: Los cambios solo afectan dónde se guardan los datos

## 🎓 Ejemplo Práctico

```bash
# Sesión 1 (Lunes 8:00 AM)
$ python src/main.py --plan workspace/EJEMPLO-00000/Plan.yml
✓ Creada: Result/Run_1/

# Sesión 2 (Lunes 10:00 AM) - Cambio 1 realizado
$ python src/main.py --plan workspace/EJEMPLO-00000/Plan.yml
✓ Creada: Result/Run_2/

# Sesión 3 (Martes 9:00 AM) - Cambio 2 realizado
$ python src/main.py --plan workspace/EJEMPLO-00000/Plan.yml
✓ Creada: Result/Run_3/

# Comparación posterior
$ diff Result/Run_1/Paso1/output.csv Result/Run_2/Paso1/output.csv
# Muestra exactamente qué cambió

$ diff Result/Run_2/Paso1/output.csv Result/Run_3/Paso1/output.csv
# Muestra qué cambió nuevamente

# ✅ Historial y trazabilidad completo
```

---

## 📝 Conclusión

La nueva estructura **Run_X** proporciona:

✅ **Claridad**: Cada ejecución es evidente  
✅ **Historial**: Se conservan todos los datos  
✅ **Comparación**: Fácil ver diferencias entre ejecuciones  
✅ **Auditoría**: Rastro completo de qué se ejecutó cuándo  
✅ **Automatización**: Sin intervención manual  

**Resultado**: Sistema más robusto, profesional y mantenible. 🚀

---

**Versión**: 1.0  
**Fecha**: 2026-07-15  
**Estado**: ✅ IMPLEMENTADO Y VALIDADO
