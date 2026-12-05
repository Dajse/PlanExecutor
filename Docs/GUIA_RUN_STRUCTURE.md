# 📊 Estructura de Ejecuciones Run_X - Guía Completa

## 🎯 Objetivo del Cambio

**Antes:**
```
Result/
  ├── Paso1/
  ├── Paso2/
  └── Paso3/
```

**Ahora:**
```
Result/
  ├── Run_1/
  │   ├── Paso1/
  │   ├── Paso2/
  │   └── Paso3/
  ├── Run_2/
  │   ├── Paso1/
  │   ├── Paso2/
  │   └── Paso3/
  └── Run_N/
```

## ✨ Beneficios

1. **Historial Completo**: Cada ejecución es independiente y guardada con su propia carpeta
2. **Trazabilidad**: Fácil identificar qué se ejecutó en qué momento
3. **Comparación**: Comparar resultados entre ejecuciones es más simple
4. **Escalabilidad**: Múltiples ejecuciones sin conflictos de nombres

## 🔧 Cómo Funciona

### Detección Automática de Run

Cada vez que se ejecuta el Plan:

1. Sistema detecta la carpeta `Result/`
2. Busca todas las carpetas existentes: `Run_1`, `Run_2`, etc.
3. Calcula el siguiente número secuencial
4. Crea automáticamente `Result/Run_X/` 

### Ejemplo de Ejecuciones Múltiples

```bash
# Primera ejecución
$ python src/main.py --plan workspace/EJEMPLO-00000/Plan.yml
✓ Creada: Result/Run_1/Paso1/, Result/Run_1/Paso2/, etc.

# Segunda ejecución
$ python src/main.py --plan workspace/EJEMPLO-00000/Plan.yml
✓ Creada: Result/Run_2/Paso1/, Result/Run_2/Paso2/, etc.

# Tercera ejecución
$ python src/main.py --plan workspace/EJEMPLO-00000/Plan.yml
✓ Creada: Result/Run_3/Paso1/, Result/Run_3/Paso2/, etc.
```

## 📁 Estructura de Carpetas

Dentro de cada Run:

```
Result/Run_1/
├── Paso1/
│   ├── Fuente/
│   │   ├── script1.sql
│   │   └── script2.sql
│   ├── reporte_ejecucion_20261005_143022.csv
│   ├── reporte_ejecucion_20261005_143022.md
│   └── ... (resultados, CSVs exportados, etc.)
├── Paso2/
│   ├── Fuente/
│   ├── reporte_ejecucion_20261005_143022.csv
│   └── ...
├── reporte_ejecucion_20261005_143022.csv  (consolidado)
└── reporte_ejecucion_20261005_143022.md   (consolidado)
```

## 🔍 Visualización de Ejecuciones

Para ver todas las ejecuciones realizadas:

```bash
# En el workspace del ticket
ls -la Result/

# Ver contenido de una ejecución
ls -la Result/Run_1/
ls -la Result/Run_2/
```

## 📊 Reportes

Cada ejecución genera reportes en la carpeta del Run:

- **reporte_ejecucion_TIMESTAMP.csv** - Reporte tabular consolidado
- **reporte_ejecucion_TIMESTAMP.md** - Reporte detallado en Markdown

Ejemplo de ruta:
```
Result/Run_1/reporte_ejecucion_20261005_143022.md
Result/Run_2/reporte_ejecucion_20261005_150045.md
```

## 🔄 Comparación Entre Ejecuciones

Para comparar resultados entre Run_1 y Run_2:

```bash
# Ver diferencias en los reportes
diff Result/Run_1/Paso1/reporte_ejecucion_*.csv \
     Result/Run_2/Paso1/reporte_ejecucion_*.csv

# O comparar fuentes
diff -r Result/Run_1/Paso1/Fuente/ \
        Result/Run_2/Paso1/Fuente/
```

## 🛠️ Cambios Implementados

### Funciones Nuevas

1. **`detectar_siguiente_run_number(result_dir)`**
   - Busca directorios con patrón `Run_X`
   - Retorna el siguiente número secuencial
   - Retorna 1 si no hay ejecuciones previas

### Funciones Actualizadas

1. **`crear_carpeta_result()`**
   - Ahora crea `Result/Run_X/` automáticamente
   - Establece la variable global `current_run_dir`

2. **`procesar_paso()`**
   - Usa `current_run_dir` como base para las carpetas de pasos

3. **`generate_markdown_report()`**
   - Reportes ahora reflejan la estructura Run_X

4. **`write_to_consolidated_log()`** y **`write_to_step_log()`**
   - Escriben en la carpeta del Run actual

## 📝 Variables Globales

```python
current_run_dir = ""  # Ruta del Run actual: Result/Run_X
```

Esta variable se inicializa cuando se llama a `crear_carpeta_result()`.

## ⚠️ Notas Importantes

1. **La carpeta `Result` sigue siendo la raíz** de todos los resultados
2. **Las ejecuciones son completamente independientes**
3. **No hay límite de ejecuciones** que se puedan almacenar
4. **Los números son secuenciales** (1, 2, 3, ..., N)
5. **El sistema es automático** - no se requiere configuración manual

## 🧪 Validación

Para verificar que el sistema funciona correctamente, ejecutar:

```bash
python test_run_structure.py
```

Este test:
- ✅ Verifica primera ejecución (Run_1)
- ✅ Verifica segunda ejecución (Run_2)
- ✅ Verifica tercera ejecución (Run_3)
- ✅ Confirma números secuenciales

## 🚀 Próximos Pasos

1. Ejecutar el plan normalmente
2. Verificar que se crea `Result/Run_1/`
3. Ejecutar nuevamente
4. Verificar que se crea `Result/Run_2/`
5. Comparar resultados según sea necesario

---

**Última actualización**: 2026-07-15
**Versión**: Plan Executor 2.0 - Run Structure v1.0
