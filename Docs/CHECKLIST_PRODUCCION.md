# ✅ CHECKLIST - Ejecución en PRODUCCION

## Antes de Ejecutar

- [ ] Verificar que tienes acceso a `ejemplosql2-prod01` / `ejemplodb2-prod01`
- [ ] Verificar que la conexión a SQL Server está disponible
- [ ] Asegurar que el directorio `Result/` existe o será creado
- [ ] Revisar el archivo SQL que contiene los 6 SP_HELP commands

## Comando para Ejecutar

```bash
# Con Python de tu venv
cd ~/Tools/PlanExecutor

python src/GenertateCSVv1_PRD.py \
  --server ejemplosql2-prod01 \
  --database ejemplodb2-prod01 \
  --sql_file workspace/EJEMPLO-00000/01_scripts.sql \
  --result_dir Result/Run_2/Paso1
```

## Logs a Esperar (Positivos)

Durante la ejecución, deberías ver:

```
✅ Found GO separators - splitting by GO (like SSMS)
✅ 🔍 Detección SP_HELP: 6 comandos encontrados, skip_execute_query=True
✅ 🔍 Detectados 6 comandos SP_*/DBCC - ejecutando por separado
✅ ├─ Ejecutando comando 1/6: SP_HELP 'Datos_Anular_Afiliacion'...
✅ 📊 SELECT #1: 8 columnas, X filas
✅ ✅ Exportado → 01_scripts-result01.csv
✅ ├─ Ejecutando comando 2/6: SP_HELP 'Datos_Anular_Contrato'...
   ... (etc para comandos 3-6)
✅ ✓ Multiselect completado: 6 archivos exportados
```

## Verificar Resultado

### En Directorio Result/Run_2/Paso1/
Debes ver 6 archivos:
```
01_scripts-result01.csv
01_scripts-result02.csv
01_scripts-result03.csv
01_scripts-result04.csv
01_scripts-result05.csv
01_scripts-result06.csv
```

### Dentro de Cada CSV
Cada archivo debe contener:
- ✅ Cabeceras (nombres de columnas)
- ✅ Datos de la tabla de SP_HELP
- ✅ Información completa (no solo un nombre de objeto)

### Ejemplo Esperado
```
object_name,object_owner,object_type,created_datetime
Datos_Anular_Afiliacion,dbo,U,2020-01-15 10:30:45
... (otras filas)
```

## Si Hay Error

### Error 1: "Incorrect syntax near 'SP_HELP'"
- ❌ Significa que el código NO detectó múltiples SP_HELP
- ✅ Verificar que el archivo SQL tiene GO separators
- ✅ Asegurar que las líneas usan MAYÚSCULAS: `SP_HELP` (no `sp_help`)

### Error 2: "Login timeout expired"
- ❌ No hay conexión a SQL Server
- ✅ Verificar credenciales
- ✅ Verificar conectividad de red
- ✅ Verificar nombre del servidor

### Error 3: Archivo vacío o con solo nombres
- ❌ Significa que regresó el problema anterior (SP_HELP como DEFINITION)
- ✅ Asegurar que estás usando la versión NUEVA del código
- ✅ Revisar que SP_HELP está en keywords_with_results

## Validación de Éxito

✅ **ÉXITO si cumple todas estas condiciones:**

1. [ ] Script se ejecutó sin errores de SQL syntax
2. [ ] Se generaron 6 archivos CSV
3. [ ] Cada CSV tiene más de 1 columna
4. [ ] Cada CSV tiene datos reales (no solo nombre)
5. [ ] Logs muestran "Detectados 6 comandos"
6. [ ] Logs muestran "ejecutando por separado"
7. [ ] Cada comando generó su CSV separado
8. [ ] No hay excepciones de Python

## Documentación de Referencia

Si necesitas más información:
- [ ] RESUMEN_COMPLETO_SESION.md - Contexto completo
- [ ] SOLUCION_SP_HELP_FINAL.md - Detalles de la solución
- [ ] VERIFICACION_FINAL.md - Validaciones técnicas
- [ ] test_multiple_sp_help.sql - Caso de prueba simple

## Rollback (Si Algo Falla)

Si necesitas volver a la versión anterior:
```bash
git checkout src/GenertateCSVv1_PRD.py  # Si está en control de versión
```

## Soporte

Si hay problemas:
1. Revisar los logs completos en `Result/Run_2/Paso1/test_multiple_sp_help.log`
2. Verificar que el usuario de BD tiene permisos para ejecutar SP_HELP
3. Revisar que la versión del código tiene las modificaciones (buscar "detecta múltiples SP_HELP" en el source)

---

**Estado**: ✅ CÓDIGO LISTO PARA PRODUCCION

Puedes ejecutar el comando anterior con confianza.
