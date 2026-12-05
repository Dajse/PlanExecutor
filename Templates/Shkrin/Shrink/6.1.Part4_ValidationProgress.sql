-- Monitoreo del tamaño actual del archivo de datos principal
SELECT SIZE/128.0 AS CurrentSizeMB FROM sys.database_files WHERE file_id = 1;

-- VALIDACIÓN DESPUÉS DE ETAPA 3
-- VALIDACIÓN FINAL - ETAPA 4
SELECT 
    'ETAPA 4 FINAL COMPLETADA' AS Etapa,
    SIZE/128.0 AS TamañoFinalMB,
    ROUND(SIZE/128.0/1024, 2) AS TamañoFinalGB,
    512000 - (SIZE/128.0) AS TotalLiberadoMB,
    ROUND((512000 - SIZE/128.0)/1024, 2) AS TotalLiberadoGB,
    ROUND(((512000 - SIZE/128.0) * 100.0 / 512000), 1) AS PorcentajeReduccionTotal,
    CAST(FILEPROPERTY(name, 'SpaceUsed') AS INT)/128.0 AS EspacioRealUsadoMB,
    CASE 
        WHEN SIZE/128.0 <= 160000 THEN '🎉 OBJETIVO ALCANZADO - Proceso completado exitosamente'
        WHEN SIZE/128.0 BETWEEN 160000 AND 200000 THEN '✅ Muy buen resultado - cerca del objetivo'
        WHEN SIZE/128.0 BETWEEN 200000 AND 300000 THEN '🟡 Progreso considerable - evaluar si continuar'
        ELSE '❌ Revisar proceso - resultado no óptimo'
    END AS ResultadoFinal
FROM sys.database_files WHERE file_id = 1;