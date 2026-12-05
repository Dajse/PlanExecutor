-- Ver información actual de archivos
SELECT 
    file_id,
    name,
    physical_name,
    SIZE/128.0 AS AllocatedSpaceMB,
    CAST(FILEPROPERTY(name, 'SpaceUsed') AS INT)/128.0 AS UsedSpaceMB,
    (SIZE - CAST(FILEPROPERTY(name, 'SpaceUsed') AS INT))/128.0 AS UnusedSpaceMB,
    ((SIZE - CAST(FILEPROPERTY(name, 'SpaceUsed') AS INT))*100.0/SIZE) AS UnusedPercentage
FROM sys.database_files
WHERE type = 0;