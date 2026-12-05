
-- Script dinámico para listar todos los accesos del usuario {{nombre_usuario}}
-- Incluye roles, permisos en esquemas, tablas, vistas, procedimientos, etc.

DECLARE @usuario NVARCHAR(128) = '{{nombre_usuario}}';

-- Roles asignados
--Nombre:01_Roles_Asignados
PRINT '--- ROLES ASIGNADOS ---';
SELECT dp1.name AS Usuario, dp2.name AS Rol
FROM sys.database_role_members drm
JOIN sys.database_principals dp1 ON drm.member_principal_id = dp1.principal_id
JOIN sys.database_principals dp2 ON drm.role_principal_id = dp2.principal_id
WHERE dp1.name = @usuario;

-- Permisos explícitos a nivel de base de datos
--Nombre:02_Permisos_Explícitos_Base_Datos
PRINT '--- PERMISOS EXPLÍCITOS EN BASE DE DATOS ---';
SELECT grantee_principal.name AS Usuario, perm.permission_name AS Permiso, perm.state_desc AS Estado, perm.class_desc AS Tipo, obj.name AS Objeto
FROM sys.database_permissions perm
LEFT JOIN sys.objects obj ON perm.major_id = obj.object_id AND perm.class = 1
LEFT JOIN sys.schemas sch ON perm.major_id = sch.schema_id AND perm.class = 3
JOIN sys.database_principals grantee_principal ON perm.grantee_principal_id = grantee_principal.principal_id
WHERE grantee_principal.name = @usuario;

-- Permisos a nivel de esquema
--Nombre:03_Permisos_Esquemas
PRINT '--- PERMISOS EN ESQUEMAS ---';
SELECT sch.name AS Esquema, perm.permission_name AS Permiso, perm.state_desc AS Estado
FROM sys.database_permissions perm
JOIN sys.schemas sch ON perm.major_id = sch.schema_id AND perm.class = 3
JOIN sys.database_principals grantee_principal ON perm.grantee_principal_id = grantee_principal.principal_id
WHERE grantee_principal.name = @usuario;

-- Permisos a nivel de tabla/vista
--Nombre:04_Permisos_Tablas_Vistas
PRINT '--- PERMISOS EN TABLAS Y VISTAS ---';
SELECT obj.type_desc AS TipoObjeto, sch.name AS Esquema, obj.name AS Objeto, perm.permission_name AS Permiso, perm.state_desc AS Estado
FROM sys.database_permissions perm
JOIN sys.objects obj ON perm.major_id = obj.object_id AND perm.class = 1
JOIN sys.schemas sch ON obj.schema_id = sch.schema_id
JOIN sys.database_principals grantee_principal ON perm.grantee_principal_id = grantee_principal.principal_id
WHERE grantee_principal.name = @usuario;

-- Permisos a nivel de procedimiento almacenado
--Nombre:05_Permisos_Procedimientos
PRINT '--- PERMISOS EN PROCEDIMIENTOS ALMACENADOS ---';
SELECT sch.name AS Esquema, obj.name AS Procedimiento, perm.permission_name AS Permiso, perm.state_desc AS Estado
FROM sys.database_permissions perm
JOIN sys.objects obj ON perm.major_id = obj.object_id AND perm.class = 1 AND obj.type IN ('P', 'X')
JOIN sys.schemas sch ON obj.schema_id = sch.schema_id
JOIN sys.database_principals grantee_principal ON perm.grantee_principal_id = grantee_principal.principal_id
WHERE grantee_principal.name = @usuario;

-- Permisos a nivel de función
--Nombre:06_Permisos_Funciones
PRINT '--- PERMISOS EN FUNCIONES ---';
SELECT sch.name AS Esquema, obj.name AS Funcion, perm.permission_name AS Permiso, perm.state_desc AS Estado
FROM sys.database_permissions perm
JOIN sys.objects obj ON perm.major_id = obj.object_id AND perm.class = 1 AND obj.type IN ('FN', 'IF', 'TF')
JOIN sys.schemas sch ON obj.schema_id = sch.schema_id
JOIN sys.database_principals grantee_principal ON perm.grantee_principal_id = grantee_principal.principal_id
WHERE grantee_principal.name = @usuario;
PRINT '--- FIN DE REPORTE DE ACCESOS DEL USUARIO ---';