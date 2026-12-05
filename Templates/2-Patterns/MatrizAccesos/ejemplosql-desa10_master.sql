-- Verificar y crear usuarios si no existen
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'usuario09@empresa.com')
    CREATE USER [usuario09@empresa.com] FROM EXTERNAL PROVIDER;

IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'usuario16@empresa.com')
    CREATE USER [usuario16@empresa.com] FROM EXTERNAL PROVIDER;

IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'usuario14@empresa.com')
    CREATE USER [usuario14@empresa.com] FROM EXTERNAL PROVIDER;

IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'usuario08@empresa.com')
    CREATE USER [usuario08@empresa.com] FROM EXTERNAL PROVIDER;