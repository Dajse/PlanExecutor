-- Validacion de eliminacion de login en master
-- Ejecutar en Azure SQL Database master

PRINT '=== VALIDACION DE LOGIN EN MASTER (Azure SQL) ==='
PRINT ''

PRINT '1. Verificando existencia del login {{USERNAME}}...'
IF EXISTS (
    SELECT 1
    FROM sys.server_principals
    WHERE name = '{{USERNAME}}'
)
    PRINT '   ERROR: Login {{USERNAME}} aun existe en master'
ELSE
    PRINT '   OK: Login {{USERNAME}} no existe en master'

PRINT ''
PRINT '=== FIN DE VALIDACION ==='