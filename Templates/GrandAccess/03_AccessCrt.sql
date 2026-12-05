-- DESDE BD DESTINO

IF NOT EXISTS (
  SELECT [name]
  FROM sys.database_principals
  WHERE [name] = '{{nombre_usuario}}'
)
BEGIN
  PRINT 'El usuario ya existía, NO SE CREÓ nuevamente';
END
ELSE
BEGIN
    CREATE USER [{{nombre_usuario}}] FROM EXTERNAL PROVIDER;
  PRINT 'Usuario CREADO exitosamente';
END

