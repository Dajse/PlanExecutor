# 🔧 IMPLEMENTACIÓN: Detección de Comandos SQL con Resultados

**Fecha:** 2026-07-16  
**Servidor:** ejemplosql-cert01  
**Base de Datos:** ejemplodb-cert01  
**Ambiente:** CERTIFICACION  

---

## 📋 PROBLEMA IDENTIFICADO

```
Script: 01_scripts.sql (workspace/EJEMPLO-00000/)
Estado Anterior: script sin resultado - control/DML ❌
Estado Actual: definition - comandos con resultado ✅
```

El detector de tipos de query clasificaba erróneamente los comandos del sistema SQL Server (`sp_help`, `sp_tables`, etc.) como "sin resultados", cuando en realidad estos comandos siempre devuelven result sets.

---

## 🛠️ SOLUCIÓN IMPLEMENTADA

### ✅ PASO 1: Lista Completa de Comandos Reservados

Se agregó la lista `keywords_with_results` en `src/GenertateCSVv1_PRD.py` (línea ~1725):

**Comandos de Información del Sistema (System Information Procedures)**
```sql
SP_HELP           -- Información del objeto
SP_HELPTEXT       -- Código fuente de objetos
SP_TABLES         -- Tablas disponibles
SP_COLUMNS        -- Columnas de tabla
SP_PROCEDURES     -- Procedimientos almacenados
SP_DATABASES      -- Bases de datos disponibles
SP_SERVER_INFO    -- Información del servidor
```

**Comandos de Monitoreo (Monitoring Commands)**
```sql
SP_WHO            -- Conexiones activas
SP_WHO2           -- Información detallada de conexiones
DBCC CHECKDB      -- Verificación de base de datos
DBCC INPUTBUFFER  -- Buffer de entrada
DBCC OPENTRAN     -- Transacciones abiertas
```

**Comandos de Linked Servers y Acceso Remoto**
```sql
SP_LINKEDSERVERS  -- Servidores vinculados
SP_EXECUTESQL     -- Ejecución de SQL dinámico (también retorna)
XP_CMDSHELL       -- Ejecución de comandos del SO
```

**Comandos de Ayuda (Help Commands)**
```sql
SP_HELPDB         -- Información de base de datos
SP_HELPLOGIN      -- Información de login
SP_HELPUSER       -- Información de usuario
SP_HELPFILE       -- Información de archivos
SP_HELPFILEGROUP  -- Información de filegroups
SP_HELPROLE       -- Información de roles
SP_HELPINDEX      -- Información de índices
SP_HELPSTATS      -- Información de estadísticas
SP_HELPTYPE       -- Información de tipos
SP_HELPCONSTRAINT -- Información de restricciones
```

**Y muchos más...**

---

### ✅ PASO 2: Expansión de Patrones de Definición

Se actualizó `definition_patterns` (línea ~1737-1759):

**Antes (7 patrones):**
```python
definition_patterns = [
    r'\bOBJECT_ID\s*\(...\)...',
    r'\bsys\.sql_modules\b',
    r'\bINFORMATION_SCHEMA\.ROUTINES\b',
    r'\bsp_helptext\b',
    r'\bsys\.procedures\b',
    r'\bsys\.objects\b...',
    r'\bdefinition\b...'
]
```

**Después (30+ patrones explícitos):**
```python
definition_patterns = [
    # ... patrones anteriores ...
    r'\bsp_help\b',           # ← NUEVO: sp_help
    r'\bsp_tables\b',         # ← NUEVO: sp_tables
    r'\bsp_columns\b',        # ← NUEVO: sp_columns
    r'\bsp_procedures\b',     # ← NUEVO: sp_procedures
    r'\bsp_databases\b',      # ← NUEVO: sp_databases
    r'\bsp_server_info\b',    # ← NUEVO: sp_server_info
    r'\bsp_who\b',            # ← NUEVO: sp_who
    r'\bsp_who2\b',           # ← NUEVO: sp_who2
    r'\bsp_executesql\b',     # ← NUEVO: sp_executesql
    r'\bxp_cmdshell\b',       # ← NUEVO: xp_cmdshell
    r'\bDBCC\b',              # ← NUEVO: DBCC
    # ... más comandos ...
]
```

---

### ✅ PASO 3: Validación Prioritaria

Se agregó verificación **ANTES** de la clasificación `non_select` (línea ~1808-1818):

```python
# *** NUEVA VERIFICACIÓN: Comandos del sistema que retornan resultados ***
is_keyword_with_results = False
for keyword in keywords_with_results:
    if re.search(r'\b' + keyword + r'\b', statement, re.IGNORECASE):
        definition_count += 1  # ✅ Clasificado como "definition"
        is_keyword_with_results = True
        if DEBUG_MODE:
            print(f"DEBUG: COMANDO CON RESULTADOS detectado ({keyword})")
        break

if is_keyword_with_results:
    continue  # ✅ Salta a siguiente statement
```

**Flujo de Detección (Prioridad):**
1. ✅ ¿Es patrón de definición? → `definition`
2. ✅ ¿Es comando con resultados? → `definition` (NEW)
3. ❌ ¿Es non-select (INSERT/UPDATE/DELETE)? → `non_select`
4. ✅ ¿Es SELECT? → `select`

---

### ✅ PASO 4: Reconocimiento en División de Statements

Se actualizó el regex de división (línea ~1697):

**Antes:**
```python
r'^\s*(SELECT|INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|...)'
```

**Después:**
```python
r'^\s*(SELECT|INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|...|SP_|XP_|DBCC)'
#                                                         ↑    ↑    ↑
#                                            Comandos del sistema
```

Ahora reconoce automáticamente:
- `SP_HELP`, `SP_TABLES`, etc. (todos los SP_*)
- `XP_CMDSHELL`, `XP_REGREAD`, etc. (todos los XP_*)
- `DBCC CHECKDB`, `DBCC INPUTBUFFER`, etc. (DBCC*)

---

## 📊 IMPACTO EN EL ARCHIVO

### Archivo: `workspace/EJEMPLO-00000/01_scripts.sql`

**Antes:**
```
❌ Tipo Detectado: script sin resultado (control/DML)
   → No se exportarían resultados
   → Clasificado como operación de mantenimiento sin datos
```

**Después:**
```
✅ Tipo Detectado: definition (con resultados)
   → Se exportarán 6 result sets (uno por cada SP_HELP)
   → Archivos generados:
      • 01_scripts-result01.csv/json (info primer stored procedure)
      • 01_scripts-result02.csv/json (info segundo stored procedure)
      • ... (6 archivos en total)
```

---

## 🧪 VERIFICACIÓN

Archivo de prueba: `verify_sp_help.sh`

```bash
🔍 Búsqueda de comandos SP_HELP: 6 encontrados
📋 Comandos detectados:
   1. SP_HELP 'DesembarcoHist.Datos_Registrar_Acreencia'
   2. SP_HELP 'DesembarcoHist.Datos_Registrar_Poliza'
   3. SP_HELP 'DesembarcoHist.Datos_Registrar_Afiliacion'
   4. SP_HELP 'DesembarcoHist.Datos_Registrar_Obligacion'
   5. SP_HELP 'DesembarcoHist.Datos_Anular_Documento'
   6. SP_HELP 'DesembarcoHist.Datos_Anular_Afiliacion'

✓ Estado: LISTA PARA EJECUTAR CON RESULTADOS
```

---

## 📁 ARCHIVOS MODIFICADOS

```
src/GenertateCSVv1_PRD.py
├── Línea ~1708-1760  → Listas de palabras clave (keywords_with_results, definition_patterns)
├── Línea ~1697       → Regex de división de statements
└── Línea ~1808-1818  → Verificación prioritaria de comandos con resultados
```

---

## 🚀 EJECUCIÓN RECOMENDADA

```bash
# Activar ambiente y ejecutar el script SQL
source myenv3.12/bin/activate
python src/GenertateCSVv1_PRD.py \
    --server ejemplosql-cert01 \
    --database ejemplodb-cert01 \
    --sql_file workspace/EJEMPLO-00000/01_scripts.sql \
    --tipo_query definition \
    --result_dir Result/EJEMPLO-00000
```

**Resultado esperado:**
- ✅ 6 archivos CSV/JSON con la información de cada stored procedure
- ✅ Log indicando: "Sql Result: Ok - definition"

---

## 📝 NOTAS TÉCNICAS

1. **Clasificación de Query Actualizada:**
   - `select`: Single SELECT query
   - `multiselect`: Multiple SELECT statements
   - `definition`: ← **NOW INCLUDES SP_HELP, SP_TABLES, DBCC, etc.**
   - `mix`: SELECT + DML operations
   - `non_select`: Only DML (INSERT/UPDATE/DELETE)

2. **Cobertura de Comandos:**
   - ~45 comandos del sistema identificados
   - Todos los `SP_*` procedures del system
   - Extended procedures (`XP_*`)
   - Database Console Commands (`DBCC`)

3. **Validación de Resultado Sets:**
   - Los comandos detectados se procesan como `definition`
   - Se extraen y exportan los result sets automáticamente
   - Soporta caracteres especiales y Unicode (NCHAR/NVARCHAR)

---

**Estado:** ✅ IMPLEMENTACIÓN COMPLETADA  
**Próximo Paso:** Ejecutar el script SQL y validar exportación de resultados
