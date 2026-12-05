
# Reducción de Espacio en Azure SQL Database

## 📋 Objetivo

Reducir la asignación de espacio de la base de datos Azure SQL `ejemplodb2-prod01` de 100 GB a 40 GB para optimizar costos y eliminar espacio desperdiciado (cifras de ejemplo).

## ⚠️ Problema

- **Espacio asignado**: 102,400 MB (100 GB)
- **Espacio usado**: 41,000 MB (~40 GB)
- **Espacio desperdiciado**: 61,400 MB (~60 GB) - **60% sin usar**

### Error de Azure
> "The storage size of your database cannot be smaller than the currently allocated size. To reduce the database size, the database first needs to reclaim unused space by running DBCC SHRINKDATABASE"

```sql
DBCC SHRINKDATABASE ([ejemplodb2-prod01]);
```

## 🚀 Acciones

### Fase 1: Preparación
- ✅ Análisis del espacio actual con consulta diagnóstica
- ✅ Creación del procedimiento `usp_IncrementalShrink` para reducción gradual
- ✅ Planificación de reducción por etapas para minimizar impacto

### Fase 2: Ejecución por Etapas
1. **Etapa 1**: 100 GB → 80 GB (reducir 20 GB)
2. **Etapa 2**: 80 GB → 60 GB (reducir 20 GB)
3. **Etapa 3**: 60 GB → 50 GB (reducir 10 GB)
4. **Etapa 4**: 50 GB → 40 GB (reducir 10 GB)

### Fase 3: Validación
- Validación automática después de cada etapa
- Monitoreo continuo del progreso
- Verificaciones de seguridad integradas

## 📊 Resumen

### Beneficios Esperados
- **Espacio liberado**: ~60 GB (60% de reducción)
- **Ahorro de costos**: Significativo en Azure SQL Database
- **Optimización**: Base de datos más eficiente

### Metodología
- **Reducción incremental**: Chunks de 25-50 MB para minimizar impacto
- **Proceso controlado**: Ejecución por etapas con validaciones
- **Monitoreo continuo**: Seguimiento en tiempo real del progreso
- **Seguridad**: Validaciones automáticas y detección de problemas

### Tiempo Estimado
- **Por etapa**: 1-2 horas
- **Total**: 4-6 horas (ejecutable en diferentes ventanas de tiempo)

## 🔐 Validaciones de Seguridad

### ⚠️ Validaciones PRE-Ejecución (OBLIGATORIAS)

Ejecutar estas consultas **ANTES** de proceder con el shrink:

```sql
-- 1. Verificar transacciones activas largas (>5 min)
SELECT * FROM sys.dm_tran_active_transactions WHERE datediff(minute,transaction_begin_time,getdate()) > 5

-- 2. Verificar índices muy fragmentados (>30%)
SELECT * FROM sys.dm_db_index_physical_stats(DB_ID(),NULL,NULL,NULL,'SAMPLED') 
WHERE avg_fragmentation_in_percent > 30

-- 3. Verificar uso actual de la BD
SELECT * FROM sys.dm_db_session_space_usage WHERE session_id > 50
```

#### 🚦 Interpretación de Resultados:
- **🟢 PROCEDER**: Sin resultados o pocos resultados
- **🟡 PRECAUCIÓN**: Algunos resultados - ejecutar con monitoreo
- **🔴 ESPERAR**: Muchos resultados - posponer hasta condiciones ideales

#### 📋 Criterios de Decisión:
- **❌ Transacciones > 5 min**: ESPERAR - pueden bloquear el shrink indefinidamente
- **❌ Fragmentación > 50%**: PLANIFICAR reconstrucción masiva post-shrink
- **❌ Muchas sesiones activas**: ESPERAR ventana de mantenimiento
- **✅ Todo limpio**: PROCEDER con confianza

### 🔧 Validaciones POST-Ejecución (REQUERIDAS)

Después de cada etapa de shrink, ejecutar:

```sql
-- 1. Reconstruir índices fragmentados (>30%)
-- Identificar índices que necesitan reconstrucción
SELECT 
    OBJECT_NAME(object_id) AS tabla,
    index_id,
    avg_fragmentation_in_percent
FROM sys.dm_db_index_physical_stats(DB_ID(),NULL,NULL,NULL,'SAMPLED') 
WHERE avg_fragmentation_in_percent > 30
ORDER BY avg_fragmentation_in_percent DESC;

-- 2. Reconstruir índices críticos (ejemplo)
ALTER INDEX ALL ON [tabla_critica] REBUILD;

-- 3. Actualizar estadísticas
UPDATE STATISTICS [tabla_critica] WITH FULLSCAN;

-- 4. Verificar integridad (opcional pero recomendado)
DBCC CHECKDB WITH NO_INFOMSGS;
```

### 🧪 Modo de Prueba Seguro

**SIEMPRE ejecutar primero en modo DRY RUN:**

```sql
-- Prueba sin modificaciones reales
EXEC usp_IncrementalShrink 
    @DesiredFileSize = 409600, 
    @ShrinkChunkSize = 50, 
    @dbFileID = 1, 
    @DryRun = 1
```

**Beneficios del DRY RUN:**
- 🔍 Previsualización exacta de acciones
- ⏱️ Estimación de tiempo e iteraciones
- 🛡️ Verificación de parámetros sin riesgos
- 📊 Información detallada sobre espacios y cálculos

## Estado Actual
- ✅ Script preparado y validado
- ✅ Plan de ejecución definido
- ✅ Validaciones de seguridad documentadas
- ✅ Modo DRY RUN disponible para pruebas
- ⏳ Listo para ejecución con validaciones pre/post

## ⚠️ Consideraciones Importantes

### Riesgos Inherentes del SHRINKFILE:
1. **Fragmentación severa** - Operación causará fragmentación de índices
2. **Bloqueos prolongados** - Puede impactar operaciones normales
3. **Rendimiento temporal** - Operación intensiva de I/O
4. **Recrecimiento** - BD volverá a crecer si necesita espacio

### Requisitos para Producción:
- ✅ **Ventana de mantenimiento programada**
- ✅ **Respaldo completo reciente**
- ✅ **Notificación a usuarios** sobre posible impacto
- ✅ **Monitoreo activo** durante ejecución
- ✅ **Plan de rollback** preparado

## Próximo Paso
Una vez completada la reducción de espacio, se podrá cambiar el tamaño de la base de datos en el portal de Azure sin restricciones.
