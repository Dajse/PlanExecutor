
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


-- Tablas del esquema Final
GRANT SELECT ON OBJECT::Final.AsientoDiarioDetalle TO [{{nombre_usuario}}];
PRINT 'Acceso SELECT otorgado a Final.AsientoDiarioDetalle';
GRANT SELECT ON OBJECT::Final.AsientoDiario TO [{{nombre_usuario}}];
PRINT 'Acceso SELECT otorgado a Final.AsientoDiario';
