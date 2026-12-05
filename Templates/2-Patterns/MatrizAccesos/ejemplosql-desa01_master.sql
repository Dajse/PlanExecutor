-- Verificar y crear usuarios si no existen
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'usuario09@empresa.com')
    CREATE USER [usuario09@empresa.com] FROM EXTERNAL PROVIDER;

IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'usuario16@empresa.com')
    CREATE USER [usuario16@empresa.com] FROM EXTERNAL PROVIDER;

IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'usuario14@empresa.com')
    CREATE USER [usuario14@empresa.com] FROM EXTERNAL PROVIDER;

IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'usuario07@empresa.com')
    CREATE USER [usuario07@empresa.com] FROM EXTERNAL PROVIDER;

IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'usuario05@empresa.com')
    CREATE USER [usuario05@empresa.com] FROM EXTERNAL PROVIDER;

IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'usuario06@empresa.com')
    CREATE USER [usuario06@empresa.com] FROM EXTERNAL PROVIDER;

IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'usuario02@empresa.com')
    CREATE USER [usuario02@empresa.com] FROM EXTERNAL PROVIDER;

IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'usuario15@empresa.com')
    CREATE USER [usuario15@empresa.com] FROM EXTERNAL PROVIDER;

IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'usuario08@empresa.com')
    CREATE USER [usuario08@empresa.com] FROM EXTERNAL PROVIDER;