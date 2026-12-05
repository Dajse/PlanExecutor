-- Etapa 1: 500 GB → 400 GB
EXEC usp_IncrementalShrink @DesiredFileSize = 409600, @ShrinkChunkSize = 50, @dbFileID = 1