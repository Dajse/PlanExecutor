# Plan.yml - Nueva Estructura de Tipos ⭐ ACTUALIZADA

En el archivo `Plan.yml`, ahora utilizamos una estructura más clara y organizada con soporte para **variables dinámicas**.

## Tipos de Pasos Soportados:

- **Tipo: `sql`** - Ejecutar consultas SQL en bases de datos
- **Tipo: `python`** - Ejecutar scripts Python  
- **Tipo: `shell`** ⭐ **NUEVO** - Ejecutar comandos shell (bash/zsh)

## ⭐ **NUEVO: Sistema de Variables**

Cada paso puede definir **Variables** que se reemplazan automáticamente en archivos SQL usando el formato `{{variable}}`.

### Estructura de Variables:
```yaml
- Variables:
    VARIABLE_NAME: "valor"
    OTRA_VARIABLE: "otro_valor"
```

### Uso en Archivos SQL:
```sql
-- Ejemplo de archivo SQL con variables
SELECT * FROM {{TABLA_NAME}} 
WHERE fecha >= '{{FECHA_INICIO}}'
  AND ambiente = '{{AMBIENTE}}'
```

## Nueva Estructura:

- **Tipo**: Define si es `sql`, `python` o `shell`
- **TipoQuery**: Para SQL, define `simplequery` o `multiquery`
- **SubtipoQuery**: Para SQL, define el comportamiento específico
- **Shell**: Para shell, define `bash` o `zsh` (opcional, por defecto: bash)

## Opciones de SubtipoQuery:

### 1. `select`
- **Descripción**: Fuerza el tratamiento de todas las consultas como SELECT
- **Comportamiento**: Exporta los resultados a archivos CSV
- **Uso**: Cuando sabes que todas las consultas devuelven datos que necesitas exportar

### 2. `noSelect` 
- **Descripción**: Fuerza el tratamiento de todas las consultas como no-SELECT
- **Comportamiento**: No exporta resultados, solo ejecuta las consultas
- **Uso**: Para UPDATE, INSERT, DELETE, CREATE, DROP, etc.

### 3. `definition`
- **Descripción**: Fuerza el tratamiento como consultas de definición
- **Comportamiento**: Exporta las definiciones a archivos SQL
- **Uso**: Para obtener definiciones de stored procedures, functions, etc.

### 4. `auto` ⭐ **RECOMENDADO**
- **Descripción**: Detecta automáticamente el tipo de cada consulta
- **Comportamiento**: 
  - Analiza cada consulta individualmente
  - SELECT → Exporta a CSV
  - UPDATE/INSERT/DELETE/etc. → Solo ejecuta
  - Definiciones de SP/Functions → Exporta definición a SQL
- **Uso**: Cuando tienes archivos con consultas mixtas o quieres detección inteligente

## Ejemplos de Plan.yml:

### Despliegue Completo (SQL + Shell + Python):
```yaml
TK: MI-PROYECTO
Pasos:
  Paso1:
    - Tipo: sql
    - Servidor: mi-servidor.database.windows.net
    - BaseDatos: mi-base-datos
    - Ruta: .
    - TipoQuery: multiquery
    - SubtipoQuery: noSelect  # Ejecutar DDL/DML

  Paso2:
    - Tipo: shell
    - Script: scripts/azure_deploy.sh
    - Shell: bash
    - Argumentos: "--resource-group mi-rg --env prod"
    
  Paso3:
    - Tipo: python
    - Script: src/validar_despliegue.py
    - Argumentos: "--env prod"
    
  Paso4:
    - Tipo: shell
    - Script: scripts/send_notification.sh
    - Shell: zsh
    - Argumentos: "--message 'Despliegue completado'"
```

### ⭐ **NUEVO: Ejemplo con Variables**
```yaml
TK: DEPLOY-CON-VARIABLES
Pasos:
  ConfiguracionInicial:
    - Tipo: sql
    - Servidor: mi-servidor.database.windows.net
    - BaseDatos: mi-base-datos
    - Ruta: scripts/config
    - TipoQuery: multiquery
    - SubtipoQuery: noSelect
    - Variables:
        TABLA_PRINCIPAL: "usuarios_prod" 
        AMBIENTE: "PRODUCCION"
        FECHA_LIMITE: "2024-12-31"
        ID_APLICACION: "APP001"
    
  ValidacionDatos:
    - Tipo: sql
    - Servidor: mi-servidor.database.windows.net
    - BaseDatos: mi-base-datos
    - Ruta: scripts/validacion
    - TipoQuery: simplequery
    - SubtipoQuery: select
    - Variables:
        TABLA_AUDIT: "auditoria_acceso"
        USUARIO_SISTEMA: "sa_migracion"
```

**Archivos SQL correspondientes:**
```sql
-- scripts/config/01_create_table.sql
CREATE TABLE {{TABLA_PRINCIPAL}} (
    id int IDENTITY(1,1),
    ambiente varchar(50) DEFAULT '{{AMBIENTE}}',
    fecha_limite datetime DEFAULT '{{FECHA_LIMITE}}',
    app_id varchar(20) DEFAULT '{{ID_APLICACION}}'
)

-- scripts/validacion/verificar_datos.sql
SELECT COUNT(*) as total_registros
FROM {{TABLA_AUDIT}}
WHERE usuario = '{{USUARIO_SISTEMA}}'
  AND ambiente = '{{AMBIENTE}}'
```
    - Shell: bash
    - Argumentos: "--resource-group mi-rg --env prod"
    
  Paso3:
    - Tipo: python
    - Script: src/validar_despliegue.py
    - Argumentos: "--env prod"
    
  Paso4:
    - Tipo: shell
    - Script: scripts/send_notification.sh
    - Shell: zsh
    - Argumentos: "--message 'Despliegue completado'"
```

### Solo Shell (Azure CLI):
```yaml
TK: AZURE-DEPLOY
Pasos:
  Paso1:
    - Tipo: shell
    - Script: azure_commands.sh
    - Shell: bash
    - Argumentos: "--subscription mi-sub --rg mi-grupo"
```

### Detección Automática (Recomendado):
```yaml
TK: MI-PROYECTO
Pasos:
  Paso1:
    - Tipo: sql
    - Servidor: mi-servidor.database.windows.net
    - BaseDatos: mi-base-datos
    - Ruta: .
    - Archivos: All
    - TipoQuery: simplequery
    - SubtipoQuery: auto  # ⭐ Detecta automáticamente cada consulta
```

### Solo SELECT (Exportar datos):
```yaml
TK: MI-PROYECTO
Pasos:
  Paso1:
    - Tipo: sql
    - Servidor: mi-servidor.database.windows.net
    - BaseDatos: mi-base-datos
    - Ruta: .
    - Archivos: All
    - TipoQuery: simplequery
    - SubtipoQuery: select  # Fuerza tratamiento como SELECT
```

### Solo Comandos (No exportar):
```yaml
TK: MI-PROYECTO
Pasos:
  Paso1:
    - Tipo: sql
    - Servidor: mi-servidor.database.windows.net
    - BaseDatos: mi-base-datos
    - Ruta: .
    - Archivos: All
    - TipoQuery: simplequery
    - SubtipoQuery: noSelect  # Fuerza tratamiento como no-SELECT
```

## Lógica de Detección Automática:

Cuando usas `SubtipoQuery: auto`, el sistema analiza cada consulta y detecta:

### ✅ SELECT (Exporta a CSV):
- `SELECT * FROM tabla`
- `WITH cte AS (...) SELECT ...`
- Consultas que devuelven datos

### ❌ NON-SELECT (Solo ejecuta):
- `UPDATE tabla SET ...`
- `INSERT INTO tabla ...`
- `DELETE FROM tabla ...`
- `CREATE TABLE ...`
- `DROP TABLE ...`
- `EXEC stored_procedure`
- `SELECT @variable = valor`

### 📄 DEFINITION (Exporta definición a SQL):
- `SELECT definition FROM sys.sql_modules WHERE OBJECT_ID(...)`
- Consultas que obtienen definiciones de objetos de base de datos

## Ventajas de usar `auto`:
1. **Flexibilidad**: Un solo Plan.yml para archivos con consultas mixtas
2. **Inteligencia**: Detecta automáticamente qué hacer con cada consulta
3. **Menos configuración**: No necesitas saber de antemano qué tipo de consultas tienes
4. **Mejor logging**: Muestra qué tipo se detectó para cada consulta

---

## 🆕 Campo Extension ⭐ **NUEVO**

El campo `Extension` permite especificar la extensión de los archivos de exportación.

### Opciones de Extension:

- **`csv`** (por defecto para SELECT): Exporta datos en formato CSV
- **`sql`**: Exporta como archivo SQL (INSERT statements para datos, o definición para consultas de definición)
- **`txt`**: Exporta como archivo de texto plano
- **Otras extensiones**: Se guardará con la extensión especificada en formato CSV

### Ejemplos con Extension:

#### Exportar datos a SQL (INSERT statements):
```yaml
TK: MI-PROYECTO
Pasos:
  Paso1:
    - Tipo: sql
    - Servidor: mi-servidor.database.windows.net
    - BaseDatos: mi-base-datos
    - Ruta: .
    - Archivos: All
    - TipoQuery: multiquery
    - SubtipoQuery: select
    - Extension: sql  # ⭐ Exportará INSERT statements en lugar de CSV
```

#### Exportar definiciones manteniendo formato SQL:
```yaml
TK: MI-PROYECTO
Pasos:
  Paso1:
    - Tipo: sql
    - Servidor: mi-servidor.database.windows.net
    - BaseDatos: mi-base-datos
    - Ruta: .
    - Archivos: All
    - TipoQuery: multiquery
    - SubtipoQuery: definition
    - Extension: sql  # Mantiene el formato SQL (comportamiento por defecto para definition)
```

#### Exportar a archivo de texto:
```yaml
TK: MI-PROYECTO
Pasos:
  Paso1:
    - Tipo: sql
    - Servidor: mi-servidor.database.windows.net
    - BaseDatos: mi-base-datos
    - Ruta: .
    - Archivos: All
    - TipoQuery: multiquery
    - SubtipoQuery: select
    - Extension: txt  # ⭐ Exportará como archivo .txt
```

### Comportamiento por defecto sin Extension:
- **SELECT**: `.csv`
- **DEFINITION**: `.sql`

### Casos de uso para Extension:
1. **Extension: sql con SubtipoQuery: select** → Genera INSERT statements para importar datos
2. **Extension: txt** → Para integración con sistemas que requieren archivos de texto
3. **Extension: csv** → Formato estándar para análisis de datos

---

## ⭐ **NUEVAS FUNCIONALIDADES TÉCNICAS**

### 🔧 Sistema de Variables Avanzado

#### Funciones Implementadas:
- **`extraer_variables(detalles)`**: Extrae las variables definidas en un paso del Plan.yml
- **`reemplazar_variables_en_archivo(archivo_path, variables)`**: Lee un archivo SQL y reemplaza variables con formato `{{variable}}`
- **`mostrar_variables(variables, paso)`**: Muestra las variables y sus valores de forma organizada

#### Características:
- ✅ **Archivos temporales seguros**: Las variables se reemplazan en archivos temporales que se eliminan automáticamente
- ✅ **Soporte múltiples encodings**: UTF-8, UTF-8-BOM, Latin1, CP1252
- ✅ **Variables anidadas**: Se pueden definir como listas o diccionarios en el YAML
- ✅ **Debug mode**: Muestra detalles del reemplazo de variables cuando está activado

#### Ejemplo de uso interno:
```python
# Archivo SQL original:
SELECT * FROM {{TABLA}} WHERE id = {{ID}}

# Con variables: TABLA="usuarios", ID="123"
# Resultado temporal:
SELECT * FROM usuarios WHERE id = 123
```

### 📊 Sistema de Reportes Mejorado

#### Nuevos Tipos de Reportes:
1. **Reporte Consolidado**: `reporte_ejecucion_{timestamp}.csv`
2. **Reportes por Paso**: `Result/{paso}/reporte_ejecucion_{timestamp}.csv`  
3. **Reporte Markdown**: `reporte_ejecucion_{timestamp}.md`

#### Funciones Implementadas:
- **`get_consolidated_report_path(base_dir)`**: Retorna ruta del reporte principal con timestamp
- **`get_step_report_path(base_dir, step_name)`**: Retorna ruta del reporte específico del paso
- **`generate_unique_filename(result_dir, base_name, extension)`**: Genera nombres únicos evitando sobrescribir
- **`generate_markdown_report(...)`**: Genera reporte detallado en formato Markdown

#### Características:
- ✅ **Timestamps únicos**: Cada ejecución genera archivos con timestamp único
- ✅ **No sobrescritura**: Algoritmo inteligente para evitar pérdida de datos
- ✅ **Salida completa**: Captura toda la salida de consola en el reporte Markdown
- ✅ **Filtrado inteligente**: Omite entradas "Simuladas" de los reportes CSV

### ⚠️ Detección de Procesos Concurrentes

#### Función Implementada:
- **`detectar_procesos_concurrentes()`**: Detecta otros procesos de Plan Executor ejecutándose

#### Características:
- ✅ **Detección automática**: Busca procesos que contengan `python.*main.py`
- ✅ **Advertencias visuales**: Muestra PIDs de procesos concurrentes
- ✅ **No bloquea**: Si falla la detección, continúa la ejecución
- ✅ **Filtro inteligente**: Excluye el propio proceso de la lista

#### Mensaje típico:
```
⚠️  ADVERTENCIA: Detectados 2 procesos concurrentes de Plan Executor
   PIDs: 12345, 67890
   💡 Esto puede causar interferencias. Considera finalizar otros procesos primero.
```

### 🐛 Modo Debug Global

#### Variables y Funciones:
- **Variable global**: `debug_mode = False`
- **Función**: `set_debug_mode(debug)`
- **Integración**: Se propaga a `GenertateCSVv1_PRD.DEBUG_MODE`

#### Mensajes Debug Implemented:
```python
# Reemplazo de variables
DEBUG: Reemplazando {{TABLA}} con usuarios_prod

# Archivos temporales
DEBUG: Archivo temporal creado con variables reemplazadas: /path/temp_file.sql
DEBUG: Archivo temporal eliminado: /path/temp_file.sql
```

### 📺 Sistema de Captura de Salida

#### Funciones Implementadas:
- **`captured_print(*args, **kwargs)`**: Versión personalizada de print() que captura salida
- **`clean_ansi_colors(text)`**: Elimina códigos ANSI de color del texto
- **`set_capture_output(output_list, capture_flag)`**: Configura captura en GenertateCSVv1_PRD

#### Variables Globales:
```python
console_output = []        # Lista para capturar salida de consola  
capturing_output = False   # Flag para controlar cuándo capturar
```

#### Integración entre archivos:
- **main.py**: Controlador principal de captura
- **GenertateCSVv1_PRD.py**: Recibe configuración via `set_capture_output()`

### 🔄 Refactoring de Compatibilidad

#### BD_SQL_Executor.py → Wrapper:
```python
# Actúa como wrapper para mantener compatibilidad
from GenertateCSVv1_PRD import sql_execute
__all__ = ['sql_execute']
```

#### Características:
- ✅ **Compatible hacia atrás**: Código existente sigue funcionando
- ✅ **Importación simplificada**: Consolida funcionalidad en GenertateCSVv1_PRD
- ✅ **Mantenimiento**: Facilita futuras actualizaciones

---

## 🔧 **VARIABLES GLOBALES Y FUNCIONES CRÍTICAS**

### Variables Globales de Estado (main.py):
```python
workspace = ""                    # Directorio de trabajo actual
interactive_mode = True          # Controla si se pide confirmación al usuario  
auto_execute_all = False         # Ejecución automática sin confirmación
execution_details = {}          # Almacena detalles de ejecución
console_output = []             # Lista para capturar salida de consola
capturing_output = False        # Flag para controlar cuándo capturar
debug_mode = False              # Modo debug global
execution_timestamp = ""        # Timestamp único para ejecución
```

### Funciones de Control Global:
```python
# Control de workspace y modos
set_workspace(new_workspace)     # Establece workspace globalmente
set_interactive_mode(interactive) # Controla modo interactivo
set_auto_execute_mode(auto)      # Controla modo automático
set_debug_mode(debug)            # Controla modo debug global

# Utilidades de texto y reportes
clean_ansi_colors(text)          # Elimina códigos ANSI de color
get_consolidated_report_path(base_dir)  # Ruta de reporte principal
get_step_report_path(base_dir, step_name)  # Ruta de reporte por paso
```

### Funciones de Variables SQL:
```python
# Sistema de variables en archivos SQL
extraer_variables(detalles)                          # Extrae variables del Plan.yml
reemplazar_variables_en_archivo(archivo_path, variables)  # Reemplaza {{var}} en archivos
mostrar_variables(variables, paso)                   # Muestra variables definidas
```

### Funciones de Escritura de Logs:
```python
# Sistema de logging dual
write_to_consolidated_log(workspace, step_name, file_path, result)  # Log principal
write_to_step_log(workspace, step_name, file_path, result)         # Log por paso

# Nota: Ambas funciones omiten automáticamente entradas con resultado "Simulado"
```

### Función Principal de Ejecución de Scripts:
```python
ejecutar_script(servidor, base_datos, ruta, archivo, tipo, sub_tipo, 
               result_dir, extension=None, variables=None)
```

**Cambios implementados en `ejecutar_script()`**:
- ✅ **Manejo de variables**: Crea archivos temporales con variables reemplazadas
- ✅ **Limpieza automática**: Elimina archivos temporales tras ejecución
- ✅ **Captura de salida**: Integra con sistema de captura de GenertateCSVv1_PRD
- ✅ **Debug detallado**: Muestra información de archivos temporales en modo debug
- ✅ **Gestión de errores**: Limpia archivos temporales incluso si ocurren errores

### Integración entre Módulos:
```python
# main.py configura captura en GenertateCSVv1_PRD
import GenertateCSVv1_PRD
GenertateCSVv1_PRD.set_capture_output(console_output, capturing_output)
GenertateCSVv1_PRD.DEBUG_MODE = debug_mode
```

---

## 📋 **RESUMEN DE CAMBIOS IMPLEMENTADOS**

### Funcionalidades Nuevas:
1. ✅ **Sistema de Variables Dinámicas** - Reemplazo automático de {{var}} en archivos SQL
2. ✅ **Reportes con Timestamp Único** - Evita sobrescribir reportes previos  
3. ✅ **Reportes Markdown Detallados** - Incluye salida completa de consola
4. ✅ **Detección de Procesos Concurrentes** - Previene ejecuciones conflictivas
5. ✅ **Modo Debug Global** - Información detallada para troubleshooting
6. ✅ **Captura de Salida Avanzada** - Integración entre main.py y GenertateCSVv1_PRD
7. ✅ **Generación de Archivos Únicos** - Algoritmo anti-sobrescritura inteligente

### Mejoras de Arquitectura:
1. ✅ **BD_SQL_Executor.py como Wrapper** - Mantiene compatibilidad hacia atrás
2. ✅ **Variables Globales Organizadas** - Control centralizado de estado
3. ✅ **Funciones de Utilidad Especializadas** - Separación clara de responsabilidades
4. ✅ **Integración Modular** - Comunicación eficiente entre archivos

### Compatibilidad:
- ✅ **100% Compatible hacia atrás**: Planes.yml existentes siguen funcionando
- ✅ **Opcional por paso**: Variables se pueden agregar gradualmente
- ✅ **Fallo silencioso**: Si no hay variables, funciona como antes
- ✅ **Multi-encoding**: Soporte robusto para diferentes codificaciones

---
*📝 Documentación actualizada con cambios exactos implementados en el código fuente*