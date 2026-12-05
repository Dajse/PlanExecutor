-- DESDE BD DESTINO

IF NOT EXISTS (
  SELECT [name]
  FROM sys.database_principals
  WHERE [name] = '{{nombre_usuario}}'
)
BEGIN
    CREATE USER [{{nombre_usuario}}] FROM EXTERNAL PROVIDER;
    PRINT 'Usuario CREADO exitosamente';
END
ELSE
BEGIN
    PRINT 'El usuario ya existía, NO SE CREÓ nuevamente';
END

-- Verificar y asignar rol db_datawriter
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'db_datawriter' AND type = 'R')
    PRINT 'WARNING: El rol db_datawriter no existe en la base de datos';
ELSE
BEGIN
    IF IS_ROLEMEMBER('db_datawriter', '{{nombre_usuario}}') = 1
    BEGIN
        PRINT 'INFO: El usuario {{nombre_usuario}} ya pertenece al rol db_datawriter';
    END
    ELSE
    BEGIN
        PRINT 'Asignando rol db_datawriter a {{nombre_usuario}}';
        ALTER ROLE db_datawriter ADD MEMBER [{{nombre_usuario}}];
    END
END


-- Verificar y asignar rol db_datareader
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'db_datareader' AND type = 'R')
    PRINT 'WARNING: El rol db_datareader no existe en la base de datos';
ELSE
BEGIN
    IF IS_ROLEMEMBER('db_datareader', '{{nombre_usuario}}') = 1
    BEGIN
        PRINT 'INFO: El usuario {{nombre_usuario}} ya pertenece al rol db_datareader';
    END
    ELSE
    BEGIN
        PRINT 'Asignando rol db_datareader a {{nombre_usuario}}';
        ALTER ROLE db_datareader ADD MEMBER [{{nombre_usuario}}];
    END
END

-- Verificar y asignar rol db_lector_ejemplo
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'db_lector_ejemplo' AND type = 'R')
    PRINT 'WARNING: El rol db_lector_ejemplo no existe en la base de datos';
ELSE
BEGIN
    IF IS_ROLEMEMBER('db_lector_ejemplo', '{{nombre_usuario}}') = 1
    BEGIN
        PRINT 'INFO: El usuario {{nombre_usuario}} ya pertenece al rol db_lector_ejemplo';
    END
    ELSE
    BEGIN
        PRINT 'Asignando rol db_lector_ejemplo a {{nombre_usuario}}';
        ALTER ROLE db_lector_ejemplo ADD MEMBER [{{nombre_usuario}}];
    END
END

-- Verificar y asignar rol db_escritor_ejemplo
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'db_escritor_ejemplo' AND type = 'R')
    PRINT 'WARNING: El rol db_escritor_ejemplo no existe en la base de datos';
ELSE
BEGIN
    IF IS_ROLEMEMBER('db_escritor_ejemplo', '{{nombre_usuario}}') = 1
    BEGIN
        PRINT 'INFO: El usuario {{nombre_usuario}} ya pertenece al rol db_escritor_ejemplo';
    END
    ELSE
    BEGIN
        PRINT 'Asignando rol db_escritor_ejemplo a {{nombre_usuario}}';
        ALTER ROLE db_escritor_ejemplo ADD MEMBER [{{nombre_usuario}}];
    END
END

GRANT SELECT ON SCHEMA::[CargaTramaMiBSPF_1] TO [{{nombre_usuario}}];
GRANT SELECT ON SCHEMA::[CargaTramaMiBFP_1] TO [{{nombre_usuario}}];
GRANT SELECT ON SCHEMA::[CargaTramaMiBAH] TO [{{nombre_usuario}}];
