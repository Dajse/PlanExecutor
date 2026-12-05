--Nombre:{{schema_procedure}}
SELECT definition
FROM sys.sql_modules
WHERE object_id = OBJECT_ID('{{schema_procedure}}');
