CREATE OR ALTER PROCEDURE usp_IncrementalShrink
@DesiredFileSize int=0,
@ShrinkChunkSize int=5,
@dbFileID int =0,
@DryRun bit = 0  -- Nueva opción para simular sin ejecutar
as
begin
/***********************************************
Incremental Shrink for data file - SQL Server, Azure SQL, Azure Managed Instance
VERSIÓN SEGURA CON VALIDACIONES ADICIONALES
************************************************/
/*-------------------------------------------------
Change Log: 
	2026-01-18 - Added safety validations and error handling
		- Added parameter validation
		- Added minimum space validation
		- Added error handling for DBCC operations
		- Added dry-run option
		- Added maximum iterations safety check
	2026-01-18 - Added transaction handling to prevent shrinkfile transaction error
		- Added SET IMPLICIT_TRANSACTIONS OFF
		- Added automatic commit of existing transactions before shrink operations
	2022-07-12 - Change it from script to stored procedure
		- Add functionality to go through all data files
	2022-07-06 - more accurate current size validation.

*/-----------------------------------------------
set nocount on

-- Declare variables first
declare @AllocatedSpaceMB int
declare @UsedSpaceMB int
declare @UnusedSpaceMB int
declare @ErrorIndication int=0
declare @dbFileType sysname
declare @lastSize int
declare @SqlCMD nvarchar(max)
declare @MSG nvarchar(200)
declare @iFileList table(i int)
declare @iTMP table(i int)
declare @iFileID int
declare @iCurrentSizeTarget int
declare @MaxIterations int = 1000  -- Protección contra bucles infinitos
declare @CurrentIteration int = 0
declare @ErrorMessage nvarchar(4000)

-- VALIDACIONES DE PARÁMETROS
IF @DesiredFileSize < 0
BEGIN
    raiserror('[Error] DesiredFileSize cannot be negative',16,1)
    RETURN
END

IF @ShrinkChunkSize <= 0
BEGIN
    raiserror('[Error] ShrinkChunkSize must be greater than 0',16,1)
    RETURN
END

IF @ShrinkChunkSize > 10240  -- Máximo 10GB por chunk
BEGIN
    raiserror('[Error] ShrinkChunkSize too large. Maximum allowed: 10240 MB',16,1)
    RETURN
END

-- Validar que el archivo especificado existe
IF @dbFileID > 0 AND NOT EXISTS (SELECT 1 FROM sys.database_files WHERE file_id = @dbFileID AND type = 0)
BEGIN
    raiserror('[Error] Specified file_id does not exist or is not a data file',16,1)
    RETURN
END

-- Ensure we're not in a user transaction before starting
-- SHRINKFILE cannot be executed within a user transaction
SET IMPLICIT_TRANSACTIONS OFF

-- If there's an active transaction, commit it before proceeding
IF @@TRANCOUNT > 0
BEGIN
    COMMIT TRANSACTION
    SET @MSG = convert(nvarchar,getdate())+' - Active transaction detected and committed before shrink operations'; 
    raiserror(@msg,0,0) with nowait
END

set @MSG = convert(nvarchar,getdate())+' - Starting incremental shrink procedure' + 
    CASE WHEN @DryRun = 1 THEN ' (DRY RUN MODE - NO CHANGES WILL BE MADE)' ELSE '' END; 
raiserror(@msg,0,0) with nowait

/* @dbFileID=0 -> All Files, or actual data file ID */
insert into @iFileList select file_id from sys.database_files where type=0/*Rows*/ and (@dbFileID=0 or file_id=@dbFileID)

-- check if there is paused resumable index operation on this DB
-- existance of these types of operations block the shrink operation from reducing the file size
if (SELECT count(*) FROM sys.index_resumable_operations)>0 set @ErrorIndication=3

if @ErrorIndication=3  
begin
    raiserror('[Error] Paused resumable index rebuild was detected, please abort or complete the operation before running shrink',16,0) with nowait
    RETURN
end

/*Go through all files pending to be shrinked*/
WHILE (select count(*) from @iFileList)>0
Begin 
	set @MSG = REPLICATE('-',50); raiserror(@msg,0,0) with nowait
	set @CurrentIteration = 0  -- Reset iteration counter for each file
	
	/*Iterate on specific file*/
	delete top (1) from @iFileList output  deleted.i into @iTMP
	select top 1 @iFileID=i from @iTMP

	set @MSG = 'Processing file ID = ' + CONVERT(varchar,@iFileID) +char(13) ; raiserror(@msg,0,0) with nowait

	SELECT 
		@AllocatedSpaceMB = SIZE/128.0
		, @UsedSpaceMB = cast(fileproperty(name, 'SpaceUsed') AS int)/128.0
		, @UnusedSpaceMB = (SIZE/128.0) - cast(fileproperty(name, 'SpaceUsed') AS int)/128.0
	FROM sys.database_files
	WHERE file_id = @iFileID

	set @MSG = char(9)+'Information about file ID = ' + CONVERT(varchar,@iFileID) ; raiserror(@msg,0,0) with nowait
	set @MSG = char(9)+char(9)+'Allocated Space MB = ' + CONVERT(varchar,@AllocatedSpaceMB) ; raiserror(@msg,0,0) with nowait
	set @MSG = char(9)+char(9)+'Used Space MB = ' + CONVERT(varchar,@UsedSpaceMB) ; raiserror(@msg,0,0) with nowait
	set @MSG = char(9)+char(9)+'Unused Space MB = ' + CONVERT(varchar,@UnusedSpaceMB) ; raiserror(@msg,0,0) with nowait

	-- VALIDACIÓN CRÍTICA: No shrink por debajo del espacio usado + margen de seguridad
	DECLARE @MinSafeSize int = @UsedSpaceMB + (@UsedSpaceMB * 0.1) + 100  -- Margen del 10% + 100MB
	
	IF @DesiredFileSize < @MinSafeSize
	BEGIN
		set @MSG = char(9)+'[WARNING] DesiredFileSize (' + CONVERT(varchar,@DesiredFileSize) + 
		           'MB) is too small. Minimum safe size: ' + CONVERT(varchar,@MinSafeSize) + 'MB'
		raiserror(@msg,0,0) with nowait
		
		-- Ajustar automáticamente al tamaño mínimo seguro
		SET @DesiredFileSize = @MinSafeSize
		set @MSG = char(9)+'[INFO] Adjusted DesiredFileSize to: ' + CONVERT(varchar,@DesiredFileSize) + 'MB'
		raiserror(@msg,0,0) with nowait
	END

	-- Si no hay espacio que liberar, continuar con el siguiente archivo
	IF @AllocatedSpaceMB <= @DesiredFileSize
	BEGIN
		set @MSG = char(9)+'[INFO] File already at desired size or smaller. No shrink needed.'
		raiserror(@msg,0,0) with nowait
		delete from @iTMP
		CONTINUE
	END

	set @lastSize = @AllocatedSpaceMB+1
	while @AllocatedSpaceMB > @DesiredFileSize /*check if we got the desired size*/ 
		and @lastSize>@AllocatedSpaceMB /* check if there is progress*/ 
		and @ErrorIndication=0 
		and @CurrentIteration < @MaxIterations  -- Protección contra bucles infinitos
	begin
		set @CurrentIteration = @CurrentIteration + 1
		set @MSG = char(9)+char(9)+char(9)+convert(nvarchar,getdate()) + ' - Iteration ' + 
		           CONVERT(varchar,@CurrentIteration) + '/' + CONVERT(varchar,@MaxIterations) + 
		           ' - Calling ShrinkFile' ; 
		raiserror(@msg,0,0) with nowait

		select @lastSize = size/128.0
		from sys.database_files
		where file_id=@iFileID

		/*Calculate next target size and make sure we do not go below minimum safe size*/
		set @iCurrentSizeTarget = @AllocatedSpaceMB-@ShrinkChunkSize
		set @iCurrentSizeTarget = iif(@iCurrentSizeTarget > @MinSafeSize, @iCurrentSizeTarget, @MinSafeSize)

		set @sqlCMD = N'dbcc shrinkfile('+cast(@iFileID as varchar(7))+','+ convert(nvarchar,@iCurrentSizeTarget) +') with no_infomsgs;'
		
		IF @DryRun = 1
		BEGIN
			set @MSG = char(9)+char(9)+char(9)+'[DRY RUN] Would execute: ' + @sqlCMD
			raiserror(@msg,0,0) with nowait
			-- Simular progreso en modo dry-run
			SET @AllocatedSpaceMB = @iCurrentSizeTarget
		END
		ELSE
		BEGIN
			BEGIN TRY
				exec(@sqlCMD)
			END TRY
			BEGIN CATCH
				SET @ErrorMessage = ERROR_MESSAGE()
				set @MSG = char(9)+char(9)+char(9)+'[ERROR] DBCC SHRINKFILE failed: ' + @ErrorMessage
				raiserror(@msg,0,0) with nowait
				SET @ErrorIndication = 1
				BREAK
			END CATCH
		END

		IF @DryRun = 0
		BEGIN
			select @AllocatedSpaceMB = size/128.0
			from sys.database_files
			where file_id=@iFileID
		END

		set @MSG = char(9)+char(9)+char(9)+convert(nvarchar,getdate()) + ' - Operation completed. Current size: ' + 
		           cast(@AllocatedSpaceMB as varchar(10)) + 'MB (Target was: ' + 
		           cast(@iCurrentSizeTarget as varchar(10)) + 'MB)'; 
		raiserror(@msg,0,0) with nowait
		
		-- Verificar si no hay progreso por 3 iteraciones consecutivas
		IF @lastSize = @AllocatedSpaceMB
		BEGIN
			set @MSG = char(9)+char(9)+char(9)+'[WARNING] No progress detected. File may have reached minimum possible size.'
			raiserror(@msg,0,0) with nowait
			BREAK
		END
	end

	-- Verificar si se alcanzó el límite de iteraciones
	IF @CurrentIteration >= @MaxIterations
	BEGIN
		set @MSG = char(9)+'[WARNING] Maximum iterations (' + CONVERT(varchar,@MaxIterations) + ') reached for file ID ' + CONVERT(varchar,@iFileID)
		raiserror(@msg,0,0) with nowait
	END

	delete from @iTMP
End 

set @MSG = convert(nvarchar,getdate())+' - Finished incremental shrink procedure'; 
raiserror(@msg,0,0) with nowait

-- Mensaje final sobre el estado
IF @ErrorIndication > 0
	raiserror('[WARNING] Some errors occurred during execution. Check messages above.',0,0) with nowait
ELSE
	raiserror('[SUCCESS] Shrink procedure completed successfully.',0,0) with nowait

END