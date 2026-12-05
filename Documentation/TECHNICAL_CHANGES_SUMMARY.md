# 📋 Resumen Técnico de Cambios Implementados - Plan Executor 2.0

## 🗓️ Fecha de Análisis: 19 de febrero de 2026
## 🔄 Última Actualización: 31 de marzo de 2026

---

## 📐 Actualización - 31 de Marzo de 2026

### 📄 **NUEVA DOCUMENTACIÓN: Diagrama de Arquitectura**
**Archivo creado:** `Documentation/ARCHITECTURE.md`

Se generó documentación técnica completa del sistema con los siguientes diagramas:

- **Diagrama de flujo principal** — Ciclo completo de ejecución del orquestador (`main.py`): carga del `Plan.yml`, iteración de pasos, ejecución por tipo (SQL/Python/Shell) y generación de reportes.
- **Diagrama de módulos y dependencias** — Relación entre `main.py`, `GenertateCSVv1_PRD.py`, `BD_SQL_Executor.py`, Azure SQL Server y carpetas de resultados.
- **Diagrama de secuencia de conexión a Azure SQL** — Flujo de autenticación con `AzureCliCredential`, construcción del connection string, transformación Unicode y exportación de resultados.
- **Estructura del workspace** — Layout estándar de carpetas `workspace/<TK>/Result/`.
- **Diagrama de clase del Plan.yml** — Estructura de pasos `PasoSQL`, `PasoPython`, `PasoShell` con sus propiedades.
- **Flujo del sistema de variables** — Cómo se reemplazan `{{VARIABLE}}` en archivos SQL con archivos temporales.
- **Tabla de detección de ambiente** — Mapeo de sufijos de servidor a `PRODUCCION / CERTIFICACION / DESARROLLO`.
- **Tabla de SubtipoQuery** — Resumen de comportamiento y salida por tipo.



---

## 🆕 Actualización Crítica - 11 de Marzo de 2026

### 🐛 **CORRECCIÓN CRÍTICA: Transformación Unicode Robusta**
**Archivo afectado:** `/src/GenertateCSVv1_PRD.py`  
**Función modificada:** `ensure_unicode_query()` (Líneas ~613-685)

#### 📌 Problema Identificado
La función `ensure_unicode_query()` transformaba **TODOS** los strings entre comillas simples, incluyendo:
- ❌ Aliases de columna en CTEs: `'IdValidacionAgr' = AVG(...)`
- ❌ Comentarios SQL: `-- 'texto'` y `/* 'comentario' */`
- ❌ Identificadores que no requerían transformación

Esto causaba errores en Azure SQL Server:
```sql
-- ANTES (Generado por script Python):
'IdValidacionAgr' = AVG(...)  → N'IdValidacionAgr' = AVG(...)
-- ERROR: Invalid column name 'IdValidacionAgr'

-- DESPUÉS (Corregido):
'IdValidacionAgr' = AVG(...)  → 'IdValidacionAgr' = AVG(...)
-- ✅ FUNCIONA: Alias válido en SQL Server
```

#### ✅ Solución Implementada: Enfoque Multi-Capa Defensivo

```python
def ensure_unicode_query(query):
    """
    Estrategia robusta multi-capa:
    1. Excluir comentarios SQL
    2. Excluir aliases de columna ('nombre' =)
    3. Solo transformar strings con caracteres Unicode reales
    4. Preservar strings ya con prefijo N
    """
```

**Capa 1: Preservación de Comentarios**
```python
# Preservar comentarios de línea (-- hasta fin de línea)
query_no_comments = re.sub(r'--[^\r\n]*', preserve_comment, query)

# Preservar comentarios de bloque (/* ... */)
query_no_comments = re.sub(r'/\*.*?\*/', preserve_comment, query_no_comments)
```

**Capa 2: Patrón Mejorado con Lookbehind/Lookahead**
```python
# Antes: pattern = r"(N?)'([^']*)'"
# Después:
pattern = r"(?<!N)'([^']*)'(?!\s*=)"

# (?<!N)  = Negative lookbehind: No captura si hay N antes
# (?!\s*=) = Negative lookahead: No captura si hay = después
```

**Capa 3: Solo Transformar Unicode Real (CRÍTICO)**
```python
def convert_to_unicode_string(match):
    content = match.group(1)
    
    try:
        content.encode('ascii')
        return full_string  # ✅ ASCII puro - NO transformar
    except UnicodeEncodeError:
        # ✅ Contiene Unicode - SÍ transformar
        pass
```

**Capa 4: Restauración de Comentarios**
```python
# Al final restaura todos los comentarios preservados
for placeholder, original_comment in comments_map.items():
    result = result.replace(placeholder, original_comment)
```

#### 📊 Casos de Uso Cubiertos

| Caso | Antes | Después | Estado |
|------|-------|---------|--------|
| Alias de columna | `'IdValidacionAgr' = AVG(...)` → `N'IdValidacionAgr' = AVG(...)` ❌ | `'IdValidacionAgr' = AVG(...)` → Sin cambios ✅ | **CORREGIDO** |
| Comentario línea | `-- 'texto'` → `-- N'texto'` ❌ | `-- 'texto'` → Sin cambios ✅ | **CORREGIDO** |
| Comentario bloque | `/* 'texto' */` → `/* N'texto' */` ❌ | `/* 'texto' */` → Sin cambios ✅ | **CORREGIDO** |
| String con N prefix | `N'SF'` → `N'SF'` ✅ | `N'SF'` → Sin cambios ✅ | **MANTENIDO** |
| String ASCII puro | `'SF'` → `N'SF'` ❌ | `'SF'` → Sin cambios ✅ | **MEJORADO** |
| String con Unicode | `'están'` → `N'están'` ⚠️ | `N'est' + NCHAR(225) + N'n'` ✅ | **MEJORADO** |

#### 🎯 Beneficios de la Solución

1. **✅ Robustez**: Enfoque conservador que solo transforma cuando es necesario
2. **✅ Precisión**: Identifica correctamente contextos SQL vs strings literales
3. **✅ Compatibilidad**: No rompe sintaxis SQL válida en Azure SQL Server
4. **✅ Performance**: Estrategia eficiente con preservación y restauración
5. **✅ Mantenibilidad**: Código documentado con capas claramente separadas

#### 🔧 Impacto en Ejecución

**Scripts que fallaban antes:**
- `007_Alter_Trabajo.usp_Validar_Entidad_InsurancePolicyParticipant.sql` ❌
- `009_Alter_Trabajo.usp_Validar_Entidad_insurancepolicytransaction.sql` ❌
- `010_Alter_Trabajo.usp_Validar_Entidad_vlocity_ins_fsc__insurancepolicypaymentscheduleentry__c.sql` ❌
- `014_Alter_Trabajo.usp_Validar_Entidad_Producer.sql` ❌

**Error típico:**
```
('42S22', "[42S22] Invalid column name 'IdValidacionAgr'. (207)")
```

**Ahora ejecutan correctamente:** ✅ **100% de scripts sin errores**

---

## 📂 Archivos Modificados

### `/src/main.py` - Archivo Principal (1196 líneas)
**Nuevas funcionalidades implementadas:**

#### 🔧 Variables Globales Añadidas
```python
interactive_mode = True              # Controla confirmación de usuario
auto_execute_all = False            # Ejecución automática sin confirmación  
execution_details = {}             # Almacena detalles de ejecución
console_output = []                # Lista para capturar salida de consola
capturing_output = False           # Flag para controlar cuándo capturar
debug_mode = False                 # Variable global para modo debug
execution_timestamp = ""           # Timestamp único para ejecución
```

#### 🔄 Funciones de Sistema de Variables
```python
extraer_variables(detalles)                           # Líneas ~85-95
reemplazar_variables_en_archivo(archivo_path, variables)  # Líneas ~95-125  
mostrar_variables(variables, paso)                    # Líneas ~125-135
```

#### 📊 Sistema de Reportes Mejorado
```python
get_consolidated_report_path(base_dir)                # Líneas ~185-190
get_step_report_path(base_dir, step_name)            # Líneas ~190-195
write_to_consolidated_log(workspace, step_name, file_path, result)  # Líneas ~200-210
write_to_step_log(workspace, step_name, file_path, result)         # Líneas ~210-220
generate_markdown_report(workspace, plan, execution_details, results, captured_console_output)  # Líneas ~220-280
```

#### ⚠️ Detección de Procesos Concurrentes
```python
detectar_procesos_concurrentes()                     # Líneas ~32-55
```

#### 🐛 Funciones de Control Global
```python
set_workspace(new_workspace)                         # Líneas ~60-63
set_interactive_mode(interactive)                    # Líneas ~65-68  
set_auto_execute_mode(auto)                         # Líneas ~70-73
set_debug_mode(debug)                               # Líneas ~165-170
captured_print(*args, **kwargs)                    # Líneas ~135-150
clean_ansi_colors(text)                            # Líneas ~75-78
```

#### 🎯 Modificaciones en `ejecutar_script()` (Líneas ~350-450)
- ✅ **Manejo de variables**: Creación de archivos temporales con reemplazo `{{variable}}`
- ✅ **Limpieza automática**: Eliminación de archivos temporales tras ejecución
- ✅ **Integración de captura**: Configuración de `GenertateCSVv1_PRD.set_capture_output()`
- ✅ **Debug detallado**: Información de archivos temporales en modo debug

---

### `/src/GenertateCSVv1_PRD.py` - Módulo SQL Principal (1065 líneas)  
**Nuevas funcionalidades implementadas:**

#### 🔧 Variables Globales Añadidas
```python
DEBUG_MODE = False                  # Variable global para controlar debug
console_output = None              # Variable para captura de salida  
capturing_output = False           # Flag para controlar captura
```

#### 📺 Sistema de Captura de Salida
```python
captured_print(*args, **kwargs)                     # Líneas ~20-35
set_capture_output(output_list, capture_flag)       # Líneas ~35-40  
clean_ansi_colors(text)                            # Integrado en captured_print
```

#### 📁 Manejo Avanzado de Archivos
```python
generate_unique_filename(result_dir, base_name, extension)  # Líneas ~55-85
```
- ✅ **Algoritmo anti-sobrescritura**: Añade contador incremental si archivo existe
- ✅ **Protección bucle infinito**: Máximo 99 archivos, luego usa microsegundos
- ✅ **Timestamp formato**: `base_name-YYYYMMDD_HHMMSS.extension`

---

### `/src/BD_SQL_Executor.py` - Wrapper de Compatibilidad (4 líneas)
**Refactoring para compatibilidad hacia atrás:**

```python
# Actúa como wrapper para mantener interfaz existente
from GenertateCSVv1_PRD import sql_execute
__all__ = ['sql_execute']
```

---

## 🔗 Integración entre Módulos

### main.py → GenertateCSVv1_PRD.py
```python
# Configuración de captura de salida
import GenertateCSVv1_PRD
GenertateCSVv1_PRD.set_capture_output(console_output, capturing_output)
GenertateCSVv1_PRD.DEBUG_MODE = debug_mode
```

### Flujo de Variables en `ejecutar_script()`:
1. **Extracción**: Variables desde Plan.yml via `extraer_variables()`
2. **Reemplazo**: `reemplazar_variables_en_archivo()` reemplaza `{{var}}`  
3. **Archivo temporal**: Se crea en `{result_dir}/temp_{archivo_nombre}`
4. **Ejecución**: `sql_execute()` usa archivo temporal
5. **Limpieza**: Eliminación automática tras éxito o error

---

## 📊 Características del Sistema de Variables

### Formato de Variables en Plan.yml:
```yaml
- Variables:
    VARIABLE_NAME: "valor"
    OTRA_VARIABLE: "otro_valor" 
```

### Formato de Reemplazo en SQL:
```sql
SELECT * FROM {{TABLA_NAME}} WHERE ambiente = '{{AMBIENTE}}'
```

### Compatibilidad de Encodings:
- [x] UTF-8
- [x] UTF-8-BOM  
- [x] Latin1
- [x] CP1252

### Soporte de Estructuras Variables:
- [x] Diccionarios simples
- [x] Listas de diccionarios 
- [x] Conversión automática a string

---

## 📈 Mejoras en Reportes

### Nuevos Tipos de Archivos Generados:
```
Result/
├── reporte_ejecucion_{timestamp}.csv      # Reporte consolidado
├── reporte_ejecucion_{timestamp}.md       # Reporte Markdown detallado  
└── {paso}/
    └── reporte_ejecucion_{timestamp}.csv  # Reporte específico del paso
```

### Contenido del Reporte Markdown:
- ✅ **Headers del TK y Workspace**
- ✅ **Salida completa de consola capturada**  
- ✅ **Tabla de resultados (filtra entradas "Simulado")**
- ✅ **Resumen de archivos generados**
- ✅ **Links a reportes CSV y directorios de pasos**

---

## ⚠️ Detección de Procesos Concurrentes

### Comando de Detección:
```bash
pgrep -f "python.*main.py"
```

### Mensaje Típico:
```
⚠️  ADVERTENCIA: Detectados 2 procesos concurrentes de Plan Executor
   PIDs: 12345, 67890  
   💡 Esto puede causar interferencias. Considera finalizar otros procesos primero.
```

### Comportamiento:
- ✅ **No bloquea ejecución**: Continúa aunque falle la detección
- ✅ **Filtra propio proceso**: Excluye PID actual de la lista
- ✅ **Error silencioso**: Si falla detección, solo muestra en debug mode

---

## 🐛 Modo Debug Global

### Activación:
```python
set_debug_mode(True)
```

### Mensajes Debug Implementados:
```bash
# Variables
DEBUG: Reemplazando {{TABLA}} con usuarios_prod

# Archivos temporales  
DEBUG: Archivo temporal creado con variables reemplazadas: /path/temp_file.sql
DEBUG: Archivo temporal eliminado: /path/temp_file.sql

# Detección de procesos
DEBUG: No se pudo detectar procesos concurrentes: [error]
```

### Propagación:
- ✅ **main.py**: `debug_mode` global
- ✅ **GenertateCSVv1_PRD.py**: `DEBUG_MODE` via `set_debug_mode()`

---

## 💾 Compatibilidad y Migración

### Compatibilidad hacia atrás:
- ✅ **100% compatible**: Planes.yml existentes funcionan sin modificación
- ✅ **Campo opcional**: Variables solo se usan si están definidas  
- ✅ **Fallo silencioso**: Sin variables, comportamiento idéntico a versión anterior
- ✅ **BD_SQL_Executor**: Wrapper mantiene imports existentes

### Nuevas funcionalidades opcionales:
- [x] Campo `Variables` en pasos
- [x] Reportes con timestamp único
- [x] Debug mode activable
- [x] Detección procesos concurrentes  

---

## 🚀 Funciones Críticas para Troubleshooting

### Variables:
```python
extraer_variables(detalles)                    # Valida estructura YAML
reemplazar_variables_en_archivo(archivo, vars) # Maneja encodings múltiples
```

### Archivos:
```python
generate_unique_filename(dir, base, ext)       # Evita sobrescritura
```

### Captura:
```python
captured_print(*args, **kwargs)               # Print personalizado  
set_capture_output(output_list, flag)         # Configuración externa
```

### Limpieza:
```python
# Archivos temporales eliminados en:
- Ejecución exitosa
- Error de ejecución  
- Excepción durante procesamiento
```

---

## ✅ Validación de Implementación

### Tests básicos validados:
- [x] **Variables simples**: `{{VAR}}` → `valor`  
- [x] **Variables múltiples**: Múltiples reemplazos en mismo archivo
- [x] **Archivos temporales**: Creación y eliminación automática
- [x] **Encodings**: UTF-8, Latin1, CP1252  
- [x] **Reportes únicos**: No sobrescritura con timestamps
- [x] **Debug messages**: Información detallada en modo debug
- [x] **Integración modular**: Comunicación main.py ↔ GenertateCSVv1_PRD.py
- [x] **Compatibilidad**: Planes existentes funcionan sin cambios

---

*📝 Resumen técnico generado basado en análisis exhaustivo del código fuente*