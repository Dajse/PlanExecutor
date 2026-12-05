# 🔧 FIX: Detección de Múltiples SP_HELP - Análisis Root Cause

## Problema Identificado

El script fallaba con "Incorrect syntax near 'SP_HELP'" porque la detección de múltiples comandos NO estaba funcionando.

### Log Anterior (Línea 09:34:20):
```
🔍 Detección SP_HELP: 1 comandos encontrados, skip_execute_query=False
```

**Debería haber sido**: `6 comandos encontrados, skip_execute_query=True`

## Root Cause Encontrado

La función `read_sql_file()` estaba dividiendo el contenido por GO separators ANTES de que se llamara a la detección:

```python
# En read_sql_file()
if has_go_separators:
    batches = go_pattern.split(content)  # ← DIVIDE POR GO
    return batches  # ← DEVUELVE LISTA DE 6 QUERIES
```

Entonces `queries = [SP_HELP 1, SP_HELP 2, ..., SP_HELP 6]` (lista con 6 elementos)

Pero luego se construía `full_query`:
```python
full_query = '\n'.join([q for q in queries if q.strip()])  # ← USA \n, PIERDE GO
```

Resultado: `full_query` = "SP_HELP 1\nSP_HELP 2\n...\nSP_HELP 6" (SIN GO)

Cuando la detección antigua intentaba dividir `full_query` por GO:
```python
sp_command_count = len([s.strip() for s in re.split(r'\bGO\b', full_query, flags=re.IGNORECASE)
                        if s.strip() and re.search(sp_commands_pattern, s, re.IGNORECASE)])
```

Como no había GO en `full_query`, `re.split()` devolvía una lista con 1 elemento (todo junto), y detectaba `sp_command_count = 1` ❌

## Solución Implementada

### Cambio 1: Contar en la Lista `queries` Original
```python
# ANTES (incorrecto):
sp_command_count = len([s.strip() for s in re.split(r'\bGO\b', full_query, flags=re.IGNORECASE) 
                        if s.strip() and re.search(sp_commands_pattern, s, re.IGNORECASE)])
# Devolvía: 1

# AHORA (correcto):
sp_command_count = len([q for q in queries if q.strip() and re.search(sp_commands_pattern, q, re.IGNORECASE)])
# Devuelve: 6 ✅
```

Ventaja: Cuenta directamente en la lista que `read_sql_file()` ya dividió.

### Cambio 2: Reconstruir GO en `full_query`
```python
# ANTES (sin GO):
full_query = '\n'.join([q for q in queries if q.strip()])

# AHORA (con GO):
full_query = '\nGO\n'.join([q for q in queries if q.strip()])
```

Ventaja: Cuando `handle_multiselect_query()` reciba `full_query`, podrá detectar GO correctamente para la ejecución separada.

## Verificación

El test `test_detection_fix.py` demuestra:

| Método | Resultado |
|--------|-----------|
| Antiguo (divide full_query) | 1 comando ❌ |
| Nuevo (cuenta queries) | 6 comandos ✅ |
| Nuevo + GO reconstruido | 6 comandos ✅ |

## Cambios Realizados en el Código

### Archivo: `src/GenertateCSVv1_PRD.py`

**Línea ~1443 (construcción de full_query):**
```python
# ANTES:
full_query = '\n'.join([q for q in queries if q.strip()])

# AHORA:
full_query = '\nGO\n'.join([q for q in queries if q.strip()])
```

**Línea ~1457-1458 (detección de sp_command_count):**
```python
# ANTES:
sp_command_count = len([s.strip() for s in re.split(r'\bGO\b', full_query, flags=re.IGNORECASE) 
                        if s.strip() and re.search(sp_commands_pattern, s, re.IGNORECASE)])

# AHORA:
sp_command_count = len([q for q in queries if q.strip() and re.search(sp_commands_pattern, q, re.IGNORECASE)])
```

**Línea ~1461 (log mejorado):**
```python
# ANTES:
logging.info(f"🔍 Detección SP_HELP: {sp_command_count} comandos encontrados, skip_execute_query={skip_execute_query}")

# AHORA:
logging.info(f"🔍 Detección SP_HELP: {sp_command_count} comandos encontrados (en {len(queries)} queries totales), skip_execute_query={skip_execute_query}")
```

## Flujo de Ejecución Ahora

```
1. read_sql_file() lee 01_scripts.sql
   ↓
2. Detecta GO separators → divide en 6 queries
   ↓
3. Retorna: queries = [SP_HELP 1, SP_HELP 2, ..., SP_HELP 6]
   ↓
4. auto_detect_query_type() detecta tipo = "multiselect"
   ↓
5. En bloque if tipo_query_select in ['mix', 'multiselect']:
   a. Construye: full_query = '\nGO\n'.join(queries)
   b. Cuenta en queries: sp_command_count = 6
   c. Establece: skip_execute_query = True ✅
   ↓
6. if not skip_execute_query: → FALSE, NO entra
   ↓
7. else: query_success = True
   ↓
8. Llama handle_multiselect_query() con full_query (que tiene GO)
   ↓
9. handle_multiselect_query() divide por GO:
   [SP_HELP 1, SP_HELP 2, ..., SP_HELP 6]
   ↓
10. Para cada comando:
    - Crea nuevo cursor
    - Ejecuta por separado
    - Exporta a CSV
    ↓
11. ✅ Script ejecutado correctamente, 6 CSV generados
```

## Test de Validación

```bash
python test_detection_fix.py
```

Output esperado:
```
✅ MÉTODO NUEVO (cuenta en lista queries):
   - sp_command_count: 6
   - skip_execute_query: True
```

## Próximo Paso

Ejecutar el script original en el menú para verificar que ahora detecta 6 comandos y los ejecuta por separado.
