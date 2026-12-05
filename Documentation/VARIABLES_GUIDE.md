# 🔧 Guía Completa del Sistema de Variables - Plan Executor 2.0

## 📋 Introducción

El **Sistema de Variables** permite definir valores reutilizables en los archivos `Plan.yml` que se reemplazan automáticamente en archivos SQL durante la ejecución. Esta funcionalidad mejora la mantenibilidad y flexibilidad de los scripts de base de datos.

---

## ⚙️ Sintaxis y Estructura

### Definición en Plan.yml
```yaml
TK: MI-PROYECTO
Pasos:
  NombrePaso:
    - Tipo: sql
    - Servidor: mi-servidor.database.windows.net
    - BaseDatos: mi-base-datos
    - Ruta: scripts/
    - TipoQuery: multiquery
    - SubtipoQuery: auto
    - Variables:                    # ⭐ NUEVO: Bloque de variables
        TABLA_PRINCIPAL: "usuarios_prod"
        AMBIENTE: "PRODUCCION"
        FECHA_LIMITE: "2024-12-31"
        ID_APLICACION: "APP001"
```

### Uso en Archivos SQL
```sql
-- Formato: {{NOMBRE_VARIABLE}}
SELECT * FROM {{TABLA_PRINCIPAL}} 
WHERE ambiente = '{{AMBIENTE}}'
  AND fecha_limite <= '{{FECHA_LIMITE}}'
  AND app_id = '{{ID_APLICACION}}'
```

---

## 🔍 Ejemplos Detallados

### Ejemplo 1: Configuración de Ambiente
```yaml
TK: DEPLOY-AMBIENTE
Pasos:
  ConfigurarAmbiente:
    - Tipo: sql
    - Servidor: ejemplosql-prod.database.windows.net
    - BaseDatos: mi_aplicacion
    - Ruta: ambiente/
    - TipoQuery: multiquery
    - SubtipoQuery: noSelect
    - Variables:
        NOMBRE_AMBIENTE: "PRODUCCION"
        URL_SERVICIO: "https://api.prod.company.com"
        TIMEOUT_SEGUNDOS: "30"
        MAX_CONEXIONES: "100"
```

**Archivo SQL: `ambiente/01_configurar_ambiente.sql`**
```sql
INSERT INTO configuracion_ambiente (nombre, valor, activo)
VALUES 
    ('ambiente', '{{NOMBRE_AMBIENTE}}', 1),
    ('url_servicio', '{{URL_SERVICIO}}', 1),
    ('timeout_segundos', {{TIMEOUT_SEGUNDOS}}, 1),
    ('max_conexiones', {{MAX_CONEXIONES}}, 1);

UPDATE aplicacion_configuracion 
SET ambiente_actual = '{{NOMBRE_AMBIENTE}}'
WHERE aplicacion_id = 1;
```

### Ejemplo 2: Migración de Datos con Variables
```yaml
TK: MIGRACION-DATOS
Pasos:
  MigrarTablas:
    - Tipo: sql
    - Servidor: ejemplosql-destino.database.windows.net
    - BaseDatos: nueva_aplicacion
    - Ruta: migracion/
    - TipoQuery: multiquery
    - SubtipoQuery: auto
    - Variables:
        TABLA_ORIGEN: "usuarios_legacy"
        TABLA_DESTINO: "usuarios_v2"
        FECHA_CORTE: "2024-01-01"
        LOTE_SIZE: "1000"
        SCHEMA_ORIGEN: "dbo"
        SCHEMA_DESTINO: "nuevodb"
```

**Archivo SQL: `migracion/01_migrar_usuarios.sql`**
```sql
-- Crear tabla destino si no existe
IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = '{{TABLA_DESTINO}}')
BEGIN
    CREATE TABLE {{SCHEMA_DESTINO}}.{{TABLA_DESTINO}} (
        id INT IDENTITY(1,1) PRIMARY KEY,
        usuario_id INT,
        nombre NVARCHAR(100),
        fecha_migracion DATETIME DEFAULT GETDATE()
    );
END

-- Migrar datos en lotes
INSERT INTO {{SCHEMA_DESTINO}}.{{TABLA_DESTINO}} (usuario_id, nombre)
SELECT TOP {{LOTE_SIZE}} 
    id, 
    nombre_usuario
FROM {{SCHEMA_ORIGEN}}.{{TABLA_ORIGEN}}
WHERE fecha_creacion >= '{{FECHA_CORTE}}'
  AND NOT EXISTS (
    SELECT 1 FROM {{SCHEMA_DESTINO}}.{{TABLA_DESTINO}} dest 
    WHERE dest.usuario_id = {{SCHEMA_ORIGEN}}.{{TABLA_ORIGEN}}.id
  );

-- Verificar migración
SELECT 
    '{{TABLA_ORIGEN}}' AS tabla_origen,
    COUNT(*) AS total_origen
FROM {{SCHEMA_ORIGEN}}.{{TABLA_ORIGEN}}
WHERE fecha_creacion >= '{{FECHA_CORTE}}'

UNION ALL

SELECT 
    '{{TABLA_DESTINO}}' AS tabla_destino,
    COUNT(*) AS total_migrado
FROM {{SCHEMA_DESTINO}}.{{TABLA_DESTINO}};
```

### Ejemplo 3: Multi-Paso con Variables Contextuales
```yaml
TK: DEPLOY-COMPLETO
Pasos:
  PreparacionBD:
    - Tipo: sql
    - Servidor: sqlserver.database.windows.net
    - BaseDatos: mi_app
    - Ruta: preparacion/
    - TipoQuery: multiquery
    - SubtipoQuery: noSelect
    - Variables:
        VERSION_APP: "2.1.0"
        AMBIENTE: "PRODUCCION"
        FECHA_DEPLOY: "2024-02-19"
        
  ConfiguracionInicial:
    - Tipo: sql
    - Servidor: sqlserver.database.windows.net
    - BaseDatos: mi_app
    - Ruta: configuracion/
    - TipoQuery: simplequery
    - SubtipoQuery: auto
    - Variables:
        VERSION_APP: "2.1.0"          # Reutiliza valores
        LOG_LEVEL: "INFO"
        RETENTION_DAYS: "90"
        
  ValidacionFinal:
    - Tipo: sql
    - Servidor: sqlserver.database.windows.net
    - BaseDatos: mi_app
    - Ruta: validacion/
    - TipoQuery: simplequery
    - SubtipoQuery: select
    - Variables:
        VERSION_ESPERADA: "2.1.0"
```

---

## 🔧 Funcionamiento Interno

### Flujo de Procesamiento
1. **Extracción**: `extraer_variables(detalles)` obtiene variables del Plan.yml
2. **Mostrar**: `mostrar_variables(variables, paso)` las muestra en consola  
3. **Reemplazo**: `reemplazar_variables_en_archivo()` lee el SQL y reemplaza `{{var}}`
4. **Temporal**: Se crea archivo temporal con variables reemplazadas
5. **Ejecución**: Se ejecuta el archivo temporal
6. **Limpieza**: Se elimina automáticamente el archivo temporal

### Algoritmo de Reemplazo
```python
# Pseudocódigo simplificado
def reemplazar_variables_en_archivo(archivo_path, variables):
    contenido = leer_archivo_con_encoding_multiple(archivo_path)
    
    for var_nombre, var_valor in variables.items():
        patron = f"{{{{{var_nombre}}}}}"              # {{VARIABLE}}  
        contenido = contenido.replace(patron, str(var_valor))
    
    return contenido_modificado
```

### Tipos de Variables Soportadas
```yaml
Variables:
    # Strings
    NOMBRE_TABLA: "usuarios_prod"
    
    # Números (se convierten a string)
    TIMEOUT: 30
    MAX_ROWS: 1000
    
    # Fechas
    FECHA_INICIO: "2024-01-01"
    
    # URLs
    ENDPOINT: "https://api.company.com/v1"
    
    # Booleanos (se convierten a string)
    ACTIVO: true
```

---

## ⚠️ Consideraciones Importantes

### Encoding y Compatibilidad
- **Soporte multi-encoding**: UTF-8, UTF-8-BOM, Latin1, CP1252
- **Detección automática**: Intenta múltiples encodings hasta encontrar uno válido
- **Error handling**: Si no puede leer el archivo, muestra error descriptivo

### Seguridad en Archivos Temporales
```python
# Los archivos temporales son:
- Creados en: {workspace}/Result/temp_{nombre_archivo}
- Eliminados: Automáticamente tras ejecución exitosa o con error  
- Debug info: Rutas mostradas solo en modo debug
```

### Casos Especiales
```yaml
# Variables pueden ser listas de diccionarios o diccionarios simples
Variables:
    # Formato simple (recomendado)
    VAR1: "valor1"
    VAR2: "valor2"
    
    # Formato lista también soportado
    - VAR3: "valor3" 
    - VAR4: "valor4"
```

### Modo Debug para Variables
```bash
# Activar modo debug para ver detalles de reemplazo
DEBUG: Reemplazando {{TABLA_PRINCIPAL}} con usuarios_prod
DEBUG: Archivo temporal creado con variables reemplazadas: /path/temp_01_script.sql
DEBUG: Archivo temporal eliminado: /path/temp_01_script.sql
```

---

## 📊 Ventajas del Sistema

### ✅ Reutilización
- **Consistencia**: Mismos valores en múltiples archivos
- **Mantenimiento**: Cambiar una vez, aplicar en todos lados
- **Escalabilidad**: Fácil adaptación a diferentes ambientes

### ✅ Flexibilidad  
- **Contexto por paso**: Cada paso puede tener variables diferentes
- **Valores dinámicos**: Nombres de tablas, fechas, configuraciones
- **Multi-ambiente**: Desarrollo, Certificación, Producción

### ✅ Seguridad
- **Archivos temporales**: No modifica archivos originales  
- **Cleanup automático**: Sin archivos residuales
- **Encoding robusto**: Maneja diferentes codificaciones

---

## 🚀 Mejores Prácticas

### Nomenclatura de Variables
```yaml
# ✅ Recomendado: SCREAMING_SNAKE_CASE
Variables:
    TABLA_PRINCIPAL: "usuarios"
    AMBIENTE_ACTUAL: "PROD"
    MAX_FILAS_LOTE: "1000"
    
# ❌ Evitar: nombres ambiguos
Variables:
    t: "tabla"
    x: "valor"
```

### Organización por Contexto
```yaml
# ✅ Agrupa variables relacionadas
Variables:
    # Configuración de tabla
    TABLA_USUARIOS: "usuarios_v2"
    TABLA_LOGS: "audit_log_v2"
    
    # Configuración de ambiente  
    AMBIENTE: "PRODUCCION"
    LOG_LEVEL: "INFO"
    
    # Configuración de lotes
    LOTE_SIZE: "500"
    TIMEOUT_SEG: "30"
```

### Documentación en SQL
```sql
-- Variables esperadas:
-- {{TABLA_PRINCIPAL}} - Tabla principal de usuarios
-- {{AMBIENTE}} - Ambiente de ejecución (DEV/CERT/PROD)
-- {{FECHA_CORTE}} - Fecha límite para el procesamiento

SELECT * FROM {{TABLA_PRINCIPAL}}
WHERE ambiente = '{{AMBIENTE}}'
  AND fecha_creacion >= '{{FECHA_CORTE}}'
```

---

## 🐛 Troubleshooting

### Error: Variable no definida
```
❌ Error: {{MI_VARIABLE}} no fue reemplazada
```
**Solución**: Verificar que la variable esté definida en el bloque `Variables` del paso correspondiente.

### Error: Archivo no encontrado después de reemplazo
```
❌ Error: No se pudo encontrar archivo temporal
```  
**Solución**: Verificar permisos de escritura en el directorio `Result/`.

### Error: Encoding no compatible
```
❌ Error: No se pudo leer el archivo con ningún encoding
```
**Solución**: Verificar que el archivo SQL tenga una codificación soportada (UTF-8, Latin1, CP1252).

---

*📖 Guía creada para documentar el sistema de variables implementado en Plan Executor 2.0*