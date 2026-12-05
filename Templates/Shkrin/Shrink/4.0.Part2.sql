-- Etapa 2: 400 GB → 300 GB  
EXEC usp_IncrementalShrink @DesiredFileSize = 307200, @ShrinkChunkSize = 50, @dbFileID = 1