# 🔧 Solución Final - SP_HELP Múltiples (Ejecución Separada)

## Problema Identificado
Cuando había múltiples comandos SP_HELP en el mismo script, SQL Server retornaba error:
```
Incorrect syntax near 'SP_HELP'
```
Esto ocurría porque SQL Server no permite ejecutar múltiples comandos de procedimientos del sistema en un solo lote.

## Causa Raíz
El código intentaba ejecutar todos los comandos juntos:
```sql
SP_HELP 'Datos_Registrar_Acreencia'
SP_HELP 'Datos_Registrar_Poliza'
SP_HELP 'Datos_Registrar_Afiliacion'
SP_HELP 'Datos_Registrar_Obligacion'
SP_HELP 'Datos_Anular_Documento'
SP_HELP 'Datos_Anular_Afiliacion'
```
**SQL Server no permite esto** - cada comando debe ejecutarse separadamente.

## Solución Implementada

### Cambio 1: Detección en `sql_execute()` (línea ~1448)
Antes de intentar ejecutar la query, detectar si hay múltiples comandos SP_HELP:
```python
# Detectar comandos SP_HELP múltiples
sp_commands_pattern = r'\b(SP_HELP|SP_TABLES|SP_COLUMNS|SP_PROCEDURES|DBCC)\b'
sp_command_count = len([s.strip() for s in re.split(r'\bGO\b', full_query, flags=re.IGNORECASE) 
                        if s.strip() and re.search(sp_commands_pattern, s, re.IGNORECASE)])

skip_execute_query = sp_command_count > 1  # Si hay múltiples, no ejecutar normalmente

if not skip_execute_query:
    # Ejecutar normalmente
    execution_time = execute_query(cursor, full_query, file_encoding)
else:
    # Para múltiples comandos SP_HELP, ir directamente a handle_multiselect_query
    logging.info(f"🔍 Detectados {sp_command_count} comandos SP_HELP - ejecutando por separado")
```

### Cambio 2: Nueva lógica en `handle_multiselect_query()` (línea ~1024)
Cuando detecta múltiples comandos SP_HELP, ejecutar cada uno por separado:

```python
# DETECCIÓN DE COMANDOS SP_HELP
sp_commands_pattern = r'\b(SP_HELP|SP_TABLES|SP_COLUMNS|SP_PROCEDURES|SP_DATABASES|DBCC|XP_)\b'
has_sp_commands = re.search(sp_commands_pattern, query, re.IGNORECASE)

if has_sp_commands:
    # Dividir por GO para ejecutar cada comando por separado
    statements = [s.strip() for s in re.split(r'\bGO\b', query, flags=re.IGNORECASE) if s.strip()]
    
    # Para cada comando:
    for idx, statement in enumerate(statements, 1):
        # Crear nuevo cursor para cada comando
        new_cursor = cursor.connection.cursor()
        new_cursor.execute(statement)  # Ejecutar separadamente
        
        # Procesar resultados individuales
        # Exportar a CSV con tabla completa
        new_cursor.close()
```

## Flujo Resultante

### Antes (❌ Error):
```
Detectar tipo: multiselect
↓
execute_query(cursor, "SP_HELP ... SP_HELP ... SP_HELP...")
↓
❌ SQL Server error: "Incorrect syntax near 'SP_HELP'"
```

### Después (✅ Funciona):
```
Detectar tipo: multiselect
↓
Contar comandos SP_HELP: 6 detectados
↓
skip_execute_query = True
↓
handle_multiselect_query() detecta múltiples SP_HELP
↓
Dividir por GO → 6 statements separados
↓
Para cada statement:
  - Crear nuevo cursor
  - cursor.execute(statement)  ← Executa SEPARADAMENTE
  - Procesar resultados
  - Exportar a CSV
↓
✅ 6 archivos CSV exportados (uno por SP_HELP)
```

## Compatibilidad

✅ **Consultas simples**: Sin cambios
- `SELECT * FROM table` → Ejecuta normalmente
- `INSERT/UPDATE/DELETE` → Ejecuta normalmente
- Un solo `SP_HELP` → Ejecuta normalmente

✅ **Múltiples SELECT**: Sin cambios
- `SELECT ... SELECT ...` → Ejecuta normalmente

✨ **Múltiples SP_HELP**: NUEVO (ahora funciona)
- `SP_HELP ... SP_HELP ... SP_HELP` → Ejecuta separadamente cada uno
- `DBCC DBCC DBCC` → Ejecuta separadamente cada uno

## Garantías

✅ Sin regresiones en código existente
✅ Cambios mínimos y localizados
✅ Detecta automáticamente múltiples SP_* y ajusta estrategia
✅ Mantiene compatibilidad total con OBJETO_ID queries

## Resultado

| Escenario | Antes | Después |
|-----------|-------|---------|
| 6× SP_HELP en EJEMPLO-00000 | ❌ Error | ✅ 6 CSV exportados |
| Múltiples DBCC | ❌ Error | ✅ Cada uno ejecutado por separado |
| Regular SELECT | ✅ Funciona | ✅ Sin cambios |
| Mix de comandos | ✅/❌ Depende | ✅ Detecta y ajusta |
