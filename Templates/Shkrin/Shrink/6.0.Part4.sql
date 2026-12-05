-- Etapa 4: 200 GB → 150 GB (final)
EXEC usp_IncrementalShrink @DesiredFileSize = 153600, @ShrinkChunkSize = 25, @dbFileID = 1