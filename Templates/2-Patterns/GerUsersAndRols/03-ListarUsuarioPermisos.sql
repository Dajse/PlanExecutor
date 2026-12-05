PRINT '--- PERMISOS EXPLÍCITOS EN BASE DE DATOS ---';
SELECT grantee_principal.name AS Usuario, perm.permission_name AS Permiso, perm.state_desc AS Estado, perm.class_desc AS Tipo, obj.name AS Objeto
FROM sys.database_permissions perm
LEFT JOIN sys.objects obj ON perm.major_id = obj.object_id AND perm.class = 1
LEFT JOIN sys.schemas sch ON perm.major_id = sch.schema_id AND perm.class = 3
JOIN sys.database_principals grantee_principal ON perm.grantee_principal_id = grantee_principal.principal_id