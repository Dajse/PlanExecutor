-- ===============================================
-- RESUMEN FINAL DEL PROCESO
-- ===============================================
SELECT 
    'RESUMEN PROCESO' AS Tipo,
    512000 AS EspacioInicialMB,
    SIZE/128.0 AS EspacioFinalMB,
    512000 - (SIZE/128.0) AS EspacioLiberadoMB,
    ROUND((512000 - SIZE/128.0)/1024, 2) AS EspacioLiberadoGB,
    ROUND(((512000 - SIZE/128.0) * 100.0 / 512000), 1) AS PorcentajeReduccion,
    '¡Ahora puedes cambiar el tamaño en Azure Portal!' AS ProximoPaso
FROM sys.database_files WHERE file_id = 1;