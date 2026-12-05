

/************+**db_lector_ejemplo*******************/

-- Paso 1: Crear un rol personalizado (si no existe)
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'db_lector_ejemplo' AND type = 'R')
    CREATE ROLE db_lector_ejemplo;

-- Paso 2: Asignar permisos de VIEW DEFINITION a todos los esquemas de usuario
DECLARE @schema_name NVARCHAR(128);

DECLARE schema_cursor CURSOR FOR
SELECT name FROM sys.schemas WHERE schema_id > 4 and principal_id < 16384;

OPEN schema_cursor;

FETCH NEXT FROM schema_cursor INTO @schema_name;

WHILE @@FETCH_STATUS = 0
BEGIN
    EXEC('GRANT VIEW DEFINITION ON SCHEMA::' + @schema_name + ' TO db_lector_ejemplo;');
    print 'GRANT VIEW DEFINITION ON SCHEMA::' + @schema_name + ' TO db_lector_ejemplo;'
    FETCH NEXT FROM schema_cursor INTO @schema_name;
END;

CLOSE schema_cursor;
DEALLOCATE schema_cursor;
---

-- Paso 3: Agregar el usuario al rol personalizado
--ALTER ROLE db_lector_ejemplo ADD MEMBER {{username}};

GO

/************+**db_escritor_ejemplo*********************/

-- Paso 1: Crear un rol personalizado (si aún no existe)
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'db_escritor_ejemplo' AND type = 'R')
    CREATE ROLE db_escritor_ejemplo;

-- Paso 2: Asignar permisos de ALTER y CONTROL a los esquemas
DECLARE @schema_name NVARCHAR(128);

DECLARE schema_cursor CURSOR FOR
SELECT name FROM sys.schemas WHERE schema_id > 4 and principal_id < 16384;

OPEN schema_cursor;

FETCH NEXT FROM schema_cursor INTO @schema_name;

WHILE @@FETCH_STATUS = 0
BEGIN
    -- Otorgar permisos para modificar y controlar SPs dentro del esquema
    EXEC('GRANT ALTER ON SCHEMA::' + @schema_name + ' TO db_escritor_ejemplo;');
    EXEC('GRANT CONTROL ON SCHEMA::' + @schema_name + ' TO db_escritor_ejemplo;');
    PRINT 'GRANT ALTER, CONTROL ON SCHEMA::' + @schema_name + ' TO db_escritor_ejemplo;';
    
    FETCH NEXT FROM schema_cursor INTO @schema_name;
END;

CLOSE schema_cursor;
DEALLOCATE schema_cursor;

-- Paso 3: Asignar el permiso CREATE PROCEDURE a nivel de base de datos
GRANT CREATE PROCEDURE TO db_escritor_ejemplo;

-- (Opcional) Permitir ALTER PROCEDURE a nivel de base de datos si se requiere
GRANT ALTER TO db_escritor_ejemplo;

--ALTER ROLE db_escritor_ejemplo ADD MEMBER {{username}};
--ALTER ROLE db_escritor_ejemplo ADD MEMBER {{username}};

GO

/************+**db_executor*********************/

IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'db_executor' AND type = 'R')
    CREATE ROLE db_executor;
GRANT EXECUTE TO db_executor;
--ALTER ROLE db_executor ADD MEMBER {{username}};
--ALTER ROLE ddl_admin ADD MEMBER {{username}};

GO

/************+**truncate_role*********************/

IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'truncate_role' AND type = 'R')
    CREATE ROLE truncate_role;
GRANT ALTER TO truncate_role;
GRANT CONTROL ON SCHEMA::Interface TO truncate_role
GRANT CONTROL ON SCHEMA::DesembarcoSF TO truncate_role
GRANT CONTROL ON SCHEMA::DesembarcoHist TO truncate_role
GRANT CONTROL ON SCHEMA::Trabajo TO truncate_role
GRANT CONTROL ON SCHEMA::Configuracion TO truncate_role

-- Paso 2: Asignar permisos de ALTER y CONTROL a los esquemas
DECLARE @schema_name NVARCHAR(128);

DECLARE schema_cursor CURSOR FOR
SELECT name FROM sys.schemas WHERE schema_id > 4 and principal_id < 16384;

OPEN schema_cursor;

FETCH NEXT FROM schema_cursor INTO @schema_name;

WHILE @@FETCH_STATUS = 0
BEGIN
    -- Otorgar permisos para modificar y controlar SPs dentro del esquema
    EXEC('GRANT CONTROL ON SCHEMA::' + @schema_name + ' TO truncate_role;');
    PRINT 'GRANT CONTROL ON SCHEMA::' + @schema_name + ' TO truncate_role;';
    
    FETCH NEXT FROM schema_cursor INTO @schema_name;
END;

CLOSE schema_cursor;
DEALLOCATE schema_cursor;

--ALTER ROLE truncate_role ADD MEMBER {{username}};

