-- Etapa 3: 300 GB → 200 GB
EXEC usp_IncrementalShrink @DesiredFileSize = 204800, @ShrinkChunkSize = 50, @dbFileID = 1