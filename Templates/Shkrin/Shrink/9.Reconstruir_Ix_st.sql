-- Reconstruir índices fragmentados
ALTER INDEX ALL ON [tabla_crítica] REBUILD

-- Actualizar estadísticas
UPDATE STATISTICS [tabla_crítica] WITH FULLSCAN