# 📋 COMANDOS SQL RESERVADOS CON RESULTADOS - Referencia Rápida

## ✅ Categorías de Comandos Ahora Soportados

### 1️⃣ INFORMACIÓN DEL SISTEMA
```sql
sp_help              -- Información del objeto (tabla, proc, función, etc.)
sp_helptext          -- Código fuente de stored procedures y funciones
sp_helpindex         -- Información de índices
sp_helpstats         -- Información de estadísticas
sp_helpconstraint    -- Información de restricciones
sp_helptype          -- Información de tipos de datos
```

### 2️⃣ METADATOS DE TABLAS Y COLUMNAS
```sql
sp_tables            -- Lista de tablas disponibles
sp_columns           -- Información de columnas de una tabla
sp_fkeys             -- Claves foráneas
sp_pkeys             -- Claves primarias
sp_indexes           -- Información de índices
sp_special_columns   -- Columnas especiales de una tabla
```

### 3️⃣ INFORMACIÓN DE BASE DE DATOS
```sql
sp_databases         -- Lista de bases de datos disponibles
sp_helpdb            -- Información detallada de una base de datos
sp_helpfile          -- Información de archivos de la BD
sp_helpfilegroup     -- Información de filegroups
```

### 4️⃣ INFORMACIÓN DE SEGURIDAD
```sql
sp_helplogin         -- Información de login
sp_helpuser          -- Información de usuario
sp_helprole          -- Información de roles
sp_table_privileges  -- Permisos en tablas
sp_column_privileges -- Permisos en columnas
```

### 5️⃣ PROCEDIMIENTOS ALMACENADOS
```sql
sp_procedures        -- Lista de procedimientos almacenados
sp_stored_procedures -- Información de procedimientos almacenados
sp_sproc_columns     -- Columnas de parámetros de procedimientos
sp_catalogs          -- Catálogos disponibles
```

### 6️⃣ SERVIDORES Y CONEXIONES
```sql
sp_server_info       -- Información del servidor
sp_linkedservers     -- Servidores vinculados
sp_helpserver        -- Información de servidores
sp_helpremotelogin   -- Información de login remoto
sp_who               -- Conexiones activas (versión simple)
sp_who2              -- Conexiones activas (versión extendida)
```

### 7️⃣ COMANDOS DE CONSOLA (DBCC)
```sql
DBCC CHECKDB         -- Verificación de integridad de BD
DBCC INPUTBUFFER     -- Buffer de entrada
DBCC OPENTRAN        -- Transacciones abiertas
-- ... más comandos DBCC que retornan información
```

### 8️⃣ EXTENDED PROCEDURES (Extendidas)
```sql
xp_cmdshell          -- Ejecución de comandos del sistema operativo
xp_regread           -- Lectura de registro de Windows
xp_regwrite          -- Escritura en registro de Windows
xp_regremovekey      -- Eliminación de claves de registro
xp_enumgroups        -- Enumeración de grupos
xp_fileexist         -- Verificación de existencia de archivo
xp_getnetname        -- Obtención del nombre de red
xp_getfiledetails    -- Detalles de archivo
xp_findfilelock      -- Búsqueda de bloqueos de archivo
xp_ntsec_enumgroups  -- Enumeración de grupos de NT
```

### 9️⃣ EJECUCIÓN DINÁMICA
```sql
sp_executesql        -- Ejecución de SQL dinámico (con parámetros)
```

---

## 🔧 CÓMO APARECEN EN LOS SCRIPTS

### Formato 1: Comando Simple
```sql
SP_HELP 'MyTable'
GO
```

### Formato 2: Con EXEC
```sql
EXEC sp_help 'MyProcedure'
GO
```

### Formato 3: Con Parámetros
```sql
EXECUTE sp_columns @table_name = 'MyTable'
GO
```

### Formato 4: Con Variables
```sql
DECLARE @ObjName VARCHAR(100) = 'MyTable'
EXEC sp_help @ObjName
GO
```

### Formato 5: DBCC
```sql
DBCC CHECKDB
GO
```

### Formato 6: Extended Procedures
```sql
EXEC xp_cmdshell 'dir C:\'
GO
```

---

## ✅ CLASIFICACIÓN AUTOMÁTICA

**Todos estos comandos ahora se clasifican como:**
```
TipoQuery: definition
Subtipo: sistema
Estado: ✅ CON RESULTADOS
Acción: Exportar result sets a archivos
```

---

## 📊 ESTADÍSTICAS

| Categoría | Cantidad | Ejemplos |
|-----------|----------|----------|
| Información del Sistema | 6 | sp_help, sp_helptext, sp_helpindex |
| Metadatos de BD | 7 | sp_tables, sp_columns, sp_indexes |
| Información BD | 4 | sp_databases, sp_helpdb |
| Seguridad | 5 | sp_helplogin, sp_helpuser, sp_helprole |
| Procedimientos | 4 | sp_procedures, sp_sproc_columns |
| Servidores | 7 | sp_linkedservers, sp_who, sp_who2 |
| DBCC | 3+ | DBCC CHECKDB, DBCC INPUTBUFFER |
| Extended | 10+ | xp_cmdshell, xp_regread, xp_fileexist |
| **TOTAL** | **~45+** | **Todos soportados** ✅ |

---

## 🎯 CASO DE USO: EJEMPLO-00000

```sql
-- workspace/EJEMPLO-00000/01_scripts.sql
SP_HELP 'DesembarcoHist.Datos_Registrar_Acreencia'
GO
SP_HELP 'DesembarcoHist.Datos_Registrar_Poliza'
GO
SP_HELP 'DesembarcoHist.Datos_Registrar_Afiliacion'
GO
SP_HELP 'DesembarcoHist.Datos_Registrar_Obligacion'
GO
SP_HELP 'DesembarcoHist.Datos_Anular_Documento'
GO
SP_HELP 'DesembarcoHist.Datos_Anular_Afiliacion'
GO
```

**Resultado Esperado:**
- ✅ Detectado como: `definition` (con resultados)
- ✅ Exportación: 6 archivos con información de cada stored procedure
- ✅ Formato: CSV/JSON/Excel

---

## 🚀 PRÓXIMOS PASOS

1. ✅ Implementación completada
2. ⏳ Ejecutar el script en servidor CERTIFICACION
3. ⏳ Validar exportación de resultados
4. ⏳ Documentar resultados en log

**Estado:** LISTO PARA EJECUTAR
