-- Run in Database to create user and grant permissions
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = '{{USERNAME}}')
BEGIN
    PRINT 'Creando usuario {{USERNAME}} en la base de datos';
    CREATE USER [{{USERNAME}}] FROM LOGIN [{{USERNAME}}] WITH DEFAULT_SCHEMA=[Configuracion];
END
ELSE
BEGIN
    PRINT 'El usuario {{USERNAME}} ya existe en la base de datos';
END

-- acceso al Lectura a esquema "Configuracion"
PRINT 'Otorgando permisos de lectura en el esquema Configuracion a {{USERNAME}}';
GRANT SELECT ON SCHEMA::[EsquemaEjemplo] TO [{{USERNAME}}];