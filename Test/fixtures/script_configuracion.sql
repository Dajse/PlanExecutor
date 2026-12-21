SELECT * FROM Configuracion.Parametro WITH(NOLOCK)

INSERT INTO Configuracion.Parametro (IdAgrupador, IdParametro, Descripcion, Etiqueta, ValorCorto)
VALUES (20, 0, 'Proceso de Extracción - Informes', 'Malla', 'Proceso de Extracción - Informes'),
(20, 1, 'Tipo Carga [0:Total|1:Incremental]', 'TipoCarga', '0'),
(20, 2, 'Fecha Data - Inicio [yyyy-MM-dd HH:mm:ss.fff]', 'FechaDataInicio', NULL),
(20, 3, 'Fecha Data - Fin [yyyy-MM-dd HH:mm:ss.fff]', 'FechaDataFin', NULL);

INSERT INTO Configuracion.Parametro (IdAgrupador, IdParametro, Descripcion)
VALUES (6, 5, 'Extracción Cloud'),
(6, 6, 'Extracción OnPremise');

--DELETE FROM Configuracion.Parametro WHERE IdAgrupador = 9 AND IdParametro IN (4, 5);
SELECT * FROM Configuracion.Proceso WITH(NOLOCK)

INSERT INTO Configuracion.Proceso (IdProceso, Descripcion, IdSubProceso, DescripcionSubProceso, IdSistema, FlagActivo, IdAgrupador, TipoProceso)
VALUES (15, 'Proceso de Extracción - Informes', 1, 'Generar Data Informe Lunes 06:00', 'BDI', 1, 20, 3)--,
--(15, 'Proceso de Extracción - Informes', 2, 'Extracción Indicadores Cloud - Diario', 'BDI', 1, 20, 3) --Actualizar registro

SELECT * FROM Configuracion.ProcesoDetalle WITH(NOLOCK)

INSERT INTO Configuracion.ProcesoDetalle (IdProceso, IdSubProceso, IdProcesoDetalle, ItemSincrono, OrdenEjecucion, Descripcion, IdEntidadOrigen, IdEntidadDestino)
VALUES (15, 1, 1, 1, 1, 'Extrae indicadores SF - BDI', 259, 259, 'Informe.usp_RegistrarControlIndicadoresSFBDI', 1, 5)
,(15, 1, 2, 1, 1, 'Extrae Indicadores Integridad de Datos Póliza', 261, 261, 'Informe.[usp_RegistrarControlIntegridadDatos_Poliza]', 1, 5)
--(15, 2, 1, 1, 1, 'Extracción Indicadores Cloud - Diario', 260, 260, 'Informe.usp_RegistrarControlIndicadoresSFBDI', 1, 1) --Actualizar registro;
