-- Verificar y crear usuarios si no existen, luego asignar roles
-- Usuario: usuario16@empresa.com
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'usuario16@empresa.com')
    CREATE USER [usuario16@empresa.com] FROM EXTERNAL PROVIDER;

ALTER ROLE db_datawriter ADD MEMBER [usuario16@empresa.com];
ALTER ROLE db_datareader ADD MEMBER [usuario16@empresa.com];
ALTER ROLE db_executor ADD MEMBER [usuario16@empresa.com];
GRANT SHOWPLAN TO [usuario16@empresa.com];
--ALTER ROLE db_lector_ejemplo ADD MEMBER [usuario16@empresa.com];
--ALTER ROLE db_escritor_ejemplo ADD MEMBER [usuario16@empresa.com];

-- Usuario: usuario14@empresa.com
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'usuario14@empresa.com')
    CREATE USER [usuario14@empresa.com] FROM EXTERNAL PROVIDER;

ALTER ROLE db_datawriter ADD MEMBER [usuario14@empresa.com];
ALTER ROLE db_datareader ADD MEMBER [usuario14@empresa.com];
ALTER ROLE db_executor ADD MEMBER [usuario14@empresa.com];
GRANT SHOWPLAN TO [usuario14@empresa.com];
--ALTER ROLE db_lector_ejemplo ADD MEMBER [usuario14@empresa.com];
--ALTER ROLE db_escritor_ejemplo ADD MEMBER [usuario14@empresa.com];

-- Usuario: usuario05@empresa.com
--IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'usuario05@empresa.com')
--    CREATE USER [usuario05@empresa.com] FROM EXTERNAL PROVIDER;

--ALTER ROLE db_datawriter ADD MEMBER [usuario05@empresa.com];
--ALTER ROLE db_datareader ADD MEMBER [usuario05@empresa.com];
--ALTER ROLE db_lector_ejemplo ADD MEMBER [usuario05@empresa.com];
--ALTER ROLE db_escritor_ejemplo ADD MEMBER [usuario05@empresa.com];

-- Usuario: usuario06@empresa.com
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'usuario06@empresa.com')
    CREATE USER [usuario06@empresa.com] FROM EXTERNAL PROVIDER;

ALTER ROLE db_datawriter ADD MEMBER [usuario06@empresa.com];
ALTER ROLE db_datareader ADD MEMBER [usuario06@empresa.com];
ALTER ROLE db_executor ADD MEMBER [usuario06@empresa.com];
--ALTER ROLE db_lector_ejemplo ADD MEMBER [usuario06@empresa.com];
--ALTER ROLE db_escritor_ejemplo ADD MEMBER [usuario06@empresa.com];

-- Usuario: usuario02@empresa.com
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'usuario02@empresa.com')
    CREATE USER [usuario02@empresa.com] FROM EXTERNAL PROVIDER;

ALTER ROLE db_datawriter ADD MEMBER [usuario02@empresa.com];
ALTER ROLE db_datareader ADD MEMBER [usuario02@empresa.com];
ALTER ROLE db_executor ADD MEMBER [usuario02@empresa.com];

-- Usuario: usuario15@empresa.com
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'usuario15@empresa.com')
    CREATE USER [usuario15@empresa.com] FROM EXTERNAL PROVIDER;

ALTER ROLE db_datawriter ADD MEMBER [usuario15@empresa.com];
ALTER ROLE db_datareader ADD MEMBER [usuario15@empresa.com];
ALTER ROLE db_executor ADD MEMBER [usuario15@empresa.com];

-- Usuario: usuario07@empresa.com
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'usuario07@empresa.com')
    CREATE USER [usuario07@empresa.com] FROM EXTERNAL PROVIDER;

ALTER ROLE db_datawriter ADD MEMBER [usuario07@empresa.com];
ALTER ROLE db_datareader ADD MEMBER [usuario07@empresa.com];
ALTER ROLE db_executor ADD MEMBER [usuario07@empresa.com];
GRANT SHOWPLAN TO [usuario07@empresa.com];