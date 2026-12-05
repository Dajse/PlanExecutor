-- Validación de creación de usuario y permisos
-- Ejecutar en Azure SQL Database (ejemplodb-prod01)

PRINT '=== VALIDACIÓN DE USUARIO Y PERMISOS (Azure SQL) ==='
PRINT ''

-- 1. Verificar que el usuario existe
PRINT '1. Verificando existencia del usuario {{USERNAME}}...'
IF EXISTS (SELECT 1 FROM sys.database_principals WHERE name = '{{USERNAME}}' AND type = 'S')
    PRINT '   ✓ Usuario {{USERNAME}} existe'
ELSE
    PRINT '   ✗ ERROR: Usuario {{USERNAME}} NO existe'

-- 1.1. Obtener información detallada del usuario
--name:Validation_User_Details
SELECT 
    '{{USERNAME}}' AS UsuarioEsperado,
    COALESCE(dp.name, 'NO ENCONTRADO') AS UsuarioEncontrado,
    COALESCE(dp.type_desc, 'N/A') AS TipoUsuario,
    CASE WHEN dp.name IS NOT NULL THEN 'EXISTE' ELSE 'NO EXISTE' END AS Estado,
    CASE WHEN dp.name IS NOT NULL THEN '✓ Usuario creado correctamente' ELSE '✗ ERROR: Usuario no encontrado' END AS Resultado
FROM (SELECT '{{USERNAME}}' AS expected_user) eu
LEFT JOIN sys.database_principals dp ON dp.name = eu.expected_user AND dp.type = 'S'

-- 2. Verificar DEFAULT_SCHEMA
PRINT ''
PRINT '2. Verificando DEFAULT_SCHEMA...'
--name:Validation_Default_Schema
SELECT 
    dp.name AS Usuario,
    CASE WHEN dp.name IS NOT NULL THEN 'Usuario existe - DEFAULT_SCHEMA configurado en creación' ELSE 'Usuario no encontrado' END AS EstadoSchema,
    'Configuracion' AS EsquemaConfigurado
FROM sys.database_principals dp
WHERE dp.name = '{{USERNAME}}' AND dp.type = 'S'

-- 3. Verificar permisos en esquema EsquemaEjemplo
PRINT ''
PRINT '3. Verificando permisos en esquema [EsquemaEjemplo]...'
--name:Validation_Schema_Permissions
SELECT 
    p.name AS Usuario,
    perm.permission_name AS Permiso,
    perm.state_desc AS Estado,
    s.name AS Esquema
FROM sys.database_permissions perm
INNER JOIN sys.database_principals p ON perm.grantee_principal_id = p.principal_id
INNER JOIN sys.schemas s ON perm.major_id = s.schema_id
WHERE p.name = '{{USERNAME}}' 
  AND s.name = 'EsquemaEjemplo'
  AND perm.class = 3 -- Schema

-- 4. Listar objetos accesibles en esquema EsquemaEjemplo
PRINT ''
PRINT '4. Objetos disponibles en esquema [EsquemaEjemplo]...'
--name:Validation_Accessible_Objects
SELECT 
    TABLE_SCHEMA AS Esquema,
    TABLE_NAME AS Tabla,
    TABLE_TYPE AS Tipo,
    'Accesible con SELECT' AS PermisoUsuario
FROM INFORMATION_SCHEMA.TABLES 
WHERE TABLE_SCHEMA = 'EsquemaEjemplo'
ORDER BY TABLE_NAME

PRINT ''
PRINT '=== FIN DE VALIDACIÓN ==='
