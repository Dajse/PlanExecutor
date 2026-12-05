
-- Listar miembros del rol db_datawriter
SELECT 
    r.name AS RoleName,
    m.name AS MemberName,
    m.type_desc AS MemberType,
    m.create_date AS CreateDate
FROM sys.database_role_members rm
INNER JOIN sys.database_principals r ON rm.role_principal_id = r.principal_id
INNER JOIN sys.database_principals m ON rm.member_principal_id = m.principal_id
WHERE r.name = 'db_datawriter'
ORDER BY m.name;

-- Verificar si un usuario específico pertenece al rol
SELECT 
    CASE 
        WHEN IS_ROLEMEMBER('db_datawriter', '{{nombre_usuario}}') = 1 THEN 'SÍ ES MIEMBRO'
        WHEN IS_ROLEMEMBER('db_datawriter', '{{nombre_usuario}}') = 0 THEN 'NO ES MIEMBRO'
        WHEN IS_ROLEMEMBER('db_datawriter', '{{nombre_usuario}}') IS NULL THEN 'USUARIO O ROL NO EXISTE'
    END AS EstadoMembresía;

-- Listar todos los roles de base de datos y sus miembros
SELECT 
    r.name AS RoleName,
    ISNULL(m.name, 'Sin miembros') AS MemberName,
    ISNULL(m.type_desc, '') AS MemberType
FROM sys.database_principals r
LEFT JOIN sys.database_role_members rm ON r.principal_id = rm.role_principal_id
LEFT JOIN sys.database_principals m ON rm.member_principal_id = m.principal_id
WHERE r.type = 'R' AND r.name LIKE 'db_%'
ORDER BY r.name, m.name;
