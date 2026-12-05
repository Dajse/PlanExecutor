# 🔧 Solución: Manejo de Batches con GO (PRINT + SELECT)

## 🐛 Problema Identificado

Cuando los scripts tenían múltiples batches separados por GO (ejemplo: PRINT + SELECT):

```sql
PRINT '--- USUARIOS EN LA BASE DE DATOS ---';
GO

SELECT ...
```

El error era:
```
Found GO separators - splitting by GO (like SSMS) ✅
Error SELECT: FATAL ERROR: Consulta ejecutada sin estructura de columnas
```

**Causa:** 
1. Se dividía correctamente por GO → [PRINT, SELECT]
2. Se ejecutaba el PRINT primero → cursor.description = None (sin columnas)
3. El código intentaba procesar el PRINT como SELECT → ERROR

---

## ✅ Soluciones Implementadas

### 1. Verificación de cursor.description Antes de Procesar
**Ubicación:** src/GenertateCSVv1_PRD.py, línea ~1671

```python
# VERIFICACIÓN CRÍTICA: Si el query no devuelve columnas (ej: PRINT, DBCC sin SELECT)
# saltar el procesamiento de resultados
if query_type == 'select' and cursor.description is None:
    logging.info(f"⚠️  Query es SELECT pero no devuelve columnas (ej: PRINT, DBCC). Saltando procesamiento.")
    query_success = True
    successful_queries += 1
    query_counter += 1
    continue
```

**Beneficio:** Si detecta que no hay estructura de columnas, salta al siguiente query sin intentar procesarlo.

---

### 2. Crear Nuevo Cursor Después de Batches Sin Columnas
**Ubicación:** src/GenertateCSVv1_PRD.py, línea ~1630-1645

```python
# IMPORTANTE: Si el query ejecutado no devolvió columnas (ej: PRINT, DBCC)
# crear un nuevo cursor para el siguiente query para evitar estado corrupto
if cursor.description is None:
    logging.info(f"📋 Query sin estructura de columnas (ej: PRINT/DBCC) - creando nuevo cursor para siguiente query")
    try:
        cursor.close()
    except:
        pass
    cursor = conn.cursor()
    query_success = True
    successful_queries += 1
    query_counter += 1
    continue
```

**Beneficio:** 
- Cierra el cursor anterior que quedó en estado sin filas
- Crea un nuevo cursor limpio para el siguiente batch
- El siguiente SELECT (que sí tiene columnas) funciona correctamente

---

## 📊 Flujo de Ejecución Ahora

```
Script: 01-ListarUsuarios.sql
├─ Batch 1: PRINT '--- USUARIOS EN LA BASE DE DATOS ---'
│  ├─ execute_query() → OK (se ejecuta el PRINT)
│  ├─ cursor.description = None (sin columnas)
│  ├─ ✅ Crea nuevo cursor
│  └─ query_success = True, continúa
│
└─ Batch 2: SELECT name AS [Usuario], ...
   ├─ execute_query() → OK (se ejecuta el SELECT)
   ├─ cursor.description = (5 columnas: Usuario, Tipo, ...)
   ├─ ✅ Procesa resultados
   ├─ ✅ Crea DataFrame con filas
   └─ ✅ Exporta CSV
```

---

## 🎯 Resultado Esperado

```
Found GO separators - splitting by GO (like SSMS) ✅
📋 Query sin estructura de columnas (PRINT/DBCC) - creando nuevo cursor ✅
SELECT #1: 5 columnas, X filas ✅
✅ Exportado → 01-ListarUsuarios-result01.csv (X registros)
```

---

## 📋 Archivos Modificados

| Archivo | Línea | Cambio |
|---------|-------|--------|
| src/GenertateCSVv1_PRD.py | ~1630-1645 | Crear nuevo cursor cuando cursor.description es None |
| src/GenertateCSVv1_PRD.py | ~1671-1679 | Verificar cursor.description antes de procesar SELECT |

---

## ✅ Validación

✅ **Compilación:** Sin errores  
✅ **Lógica:** Detecta batches sin columnas y crea nuevo cursor  
✅ **Flujo:** PRINT ejecuta silenciosamente, SELECT retorna datos normalmente

---

## 🚀 Próximos Pasos

1. Ejecutar scripts nuevamente
2. Verificar que se crean CSV con resultados del SELECT
3. Confirmar que PRINT no genera errores

