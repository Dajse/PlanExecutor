-- Monitoreo del tamaño actual del archivo de datos principal
SELECT SIZE/128.0 AS CurrentSizeMB FROM sys.database_files WHERE file_id = 1;

-- VALIDACIÓN DESPUÉS DE ETAPA 3
SELECT 
    'ETAPA 3 COMPLETADA' AS Etapa,
    SIZE/128.0 AS TamañoActualMB,
    ROUND(SIZE/128.0/1024, 2) AS TamañoActualGB,
    512000 - (SIZE/128.0) AS EspacioLiberadoMB,
    ROUND(((512000 - SIZE/128.0) * 100.0 / 512000), 1) AS PorcentajeReducido,
    CASE 
        WHEN SIZE/128.0 <= 210000 THEN '✅ Etapa 3 exitosa - continuar'
        WHEN SIZE/128.0 BETWEEN 210000 AND 250000 THEN '🟡 Progreso parcial - verificar'
        ELSE '❌ Revisar - poco progreso'
    END AS Estado
FROM sys.database_files WHERE file_id = 1;