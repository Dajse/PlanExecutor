-- Lista de nombres completos de SPs (esquema.nombre)
DECLARE @ProceduresToCheck TABLE (
    FullName NVARCHAR(256)
);

-- Agrega aquí los nombres completos en una sola línea
INSERT INTO @ProceduresToCheck (FullName)
VALUES 
    ('DesembarcoSF.usp_unificar_Entidad_insurancePolicy'),
    ('DesembarcoSF.usp_registrar_historia_insurancePolicy'),
    ('Trabajo.usp_Limpiar_Entidad_insurancePolicy'),
    ('Trabajo.usp_validar_Entidad_insurancePolicy'),
    ('Trabajo.usp_HOmologar_Entidad_Poliza'),
    ('final.usp_preparar_entidad_comision');

-- Tabla temporal para dividir esquema y nombre
DECLARE @SplitProcedures TABLE (
    SchemaName NVARCHAR(128),
    ProcedureName NVARCHAR(128)
);

-- Separar esquema y nombre del procedimiento
INSERT INTO @SplitProcedures (SchemaName, ProcedureName)
SELECT 
    PARSENAME(FullName, 2),  -- esquema
    PARSENAME(FullName, 1)   -- nombre del procedimiento
FROM @ProceduresToCheck;

-- Verificación usando sys.procedures y sys.schemas
SELECT 
    sp.SchemaName,
    sp.ProcedureName,
    CASE 
        WHEN EXISTS (
            SELECT 1
            FROM sys.procedures p
            INNER JOIN sys.schemas s ON p.schema_id = s.schema_id
            WHERE p.name = sp.ProcedureName AND s.name = sp.SchemaName
        ) THEN 'Existe'
        ELSE 'No existe'
    END AS Estado
FROM @SplitProcedures sp;



------------ IMPRIMIR RESULTADOS ------------

DECLARE @Schema NVARCHAR(128), @Proc NVARCHAR(128), @Estado NVARCHAR(20);

DECLARE cur CURSOR FOR
SELECT SchemaName, ProcedureName FROM @SplitProcedures;

OPEN cur;
FETCH NEXT FROM cur INTO @Schema, @Proc;

WHILE @@FETCH_STATUS = 0
BEGIN
    IF EXISTS (
        SELECT 1
        FROM sys.procedures p
        INNER JOIN sys.schemas s ON p.schema_id = s.schema_id
        WHERE p.name = @Proc AND s.name = @Schema
    )
    BEGIN
        SET @Estado = 'Existe';
        PRINT 'Existe: ' + @Schema + '.' + @Proc;
    END
    ELSE
    BEGIN
        SET @Estado = 'No existe';
        PRINT 'No existe: ' + @Schema + '.' + @Proc;
    END

    FETCH NEXT FROM cur INTO @Schema, @Proc;
END

CLOSE cur;
DEALLOCATE cur;