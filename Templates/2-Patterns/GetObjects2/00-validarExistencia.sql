Declare @schema_procedure NVARCHAR(256) = '{{schema_procedure}}';
Declare @Schema NVARCHAR(128) = LEFT(@schema_procedure, CHARINDEX('.', @schema_procedure) - 1);
Declare @Proc   NVARCHAR(128) = SUBSTRING(@schema_procedure, CHARINDEX('.', @schema_procedure) + 1, LEN(@schema_procedure));

IF EXISTS (
    SELECT 1
    FROM sys.procedures p
    INNER JOIN sys.schemas s ON p.schema_id = s.schema_id
    WHERE p.name = @Proc AND s.name = @Schema
)
BEGIN
    PRINT 'Existe: ' + @Schema + '.' + @Proc;
END
ELSE
BEGIN
    PRINT 'No existe: ' + @Schema + '.' + @Proc;
END
