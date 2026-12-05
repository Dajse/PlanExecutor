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