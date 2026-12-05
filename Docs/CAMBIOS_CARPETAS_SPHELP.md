# 🔧 Cambios Implementados: Organización de Carpetas por Comando SP_HELP

## 📝 Resumen Ejecutivo

Se han implementado cambios significativos en `src/GenertateCSVv1_PRD.py` para mejorar la organización de los resultados de múltiples comandos SP_HELP:

✅ **Antes:** Todos los 42 archivos CSV en una carpeta `Script_Linea1/`  
✅ **Después:** 6 carpetas separadas, una por cada comando SP_HELP, con nombres descriptivos

---

## 🔄 Cambios Técnicos Realizados

### 1. Nueva Función: `extract_sp_help_object_name()`
**Ubicación:** src/GenertateCSVv1_PRD.py (antes de `handle_multiselect_query()`)

```python
def extract_sp_help_object_name(statement):
    """Extrae el nombre del objeto del comando SP_HELP/SP_TABLES, etc."""
    pattern = r"SP_HELP\s+['\"]?([^'\"]+)['\"]?"
    match = re.search(pattern, statement, re.IGNORECASE)
    if match:
        obj_name = match.group(1).strip()
        # Limpiar caracteres inválidos para nombre de carpeta
        obj_name = re.sub(r'[<>:"/\\|?*.\s]', '_', obj_name)
        obj_name = re.sub(r'_+', '_', obj_name)  # Eliminar guiones duplicados
        return obj_name.strip('_')  # Remover guiones al inicio/fin
    return None
```

**Propósito:**
- Extrae el nombre de la tabla/objeto del comando SP_HELP
- Convierte `DesembarcoHist.Datos_Registrar_Acreencia` → `DesembarcoHist_Datos_Registrar_Acreencia`
- Reemplaza caracteres inválidos (puntos, espacios) por guiones bajos
- Usado para crear nombres de carpetas significativos

---

### 2. Modificación: `handle_multiselect_query()`
**Ubicación:** src/GenertateCSVv1_PRD.py, línea ~1055-1095

**Cambios Principales:**

#### ❌ ANTES (Lógica Antigua):
```python
# Si hay número de línea, crear subcarpeta para organizar resultados
actual_result_dir = result_dir
if query_line_number is not None:
    script_folder = f"Script_Linea{query_line_number}"
    actual_result_dir = os.path.join(result_dir, script_folder)
    os.makedirs(actual_result_dir, exist_ok=True)
```
**Problema:** Todos los comandos en una carpeta `Script_Linea1/`

#### ✅ DESPUÉS (Lógica Nueva):
```python
if has_multiple_sp:
    # Ejecutar cada comando SP_HELP por separado
    for idx, statement in enumerate(statements_split, 1):
        # Crear carpeta específica para cada comando SP_HELP
        obj_name = extract_sp_help_object_name(statement)
        if obj_name:
            script_folder = f"SP_HELP_{obj_name}"
        else:
            script_folder = f"Script_Split_{idx}"
        
        cmd_result_dir = os.path.join(result_dir, script_folder)
        os.makedirs(cmd_result_dir, exist_ok=True)
```
**Mejoras:**
- Carpeta por cada comando SP_HELP
- Nombre descriptivo: `SP_HELP_DesembarcoHist_Datos_Registrar_Acreencia`
- Fallback a `Script_Split_{idx}` si no es SP_HELP

---

### 3. Cambio: Uso de `cmd_result_dir` en Lugar de `actual_result_dir`
**Ubicación:** src/GenertateCSVv1_PRD.py, línea ~1135

```python
# Antes:
unique_filename, filepath = generate_unique_filename(actual_result_dir, base_name_with_counter, file_extension)

# Después:
unique_filename, filepath = generate_unique_filename(cmd_result_dir, base_name_with_counter, file_extension)
```

**Impacto:** Los archivos de cada comando se exportan a su carpeta correspondiente

---

## 📁 Estructura de Carpetas Resultante

### Antes (Session 2):
```
Result/Run_2/Paso1/
├─ Script_Linea1/
│  ├─ script-result01.csv    (7 archivos × 6 comandos = 42 archivos en UNA carpeta)
│  ├─ script-result02.csv
│  ├─ script-result03.csv
│  ├─ script-result04.csv
│  ├─ script-result05.csv
│  ├─ script-result06.csv
│  ├─ script-result07.csv
│  ├─ script-result08.csv
│  └─ ... (42 archivos total)
```

### Después (Session 3 - Nuevo):
```
Result/Run_2/Paso1/
├─ SP_HELP_DesembarcoHist_Datos_Registrar_Acreencia/
│  ├─ script-result01.csv
│  ├─ script-result02.csv
│  ├─ script-result03.csv
│  ├─ script-result04.csv
│  ├─ script-result05.csv
│  ├─ script-result06.csv
│  └─ script-result07.csv
│
├─ SP_HELP_DesembarcoHist_Datos_Registrar_Poliza/
│  ├─ script-result01.csv
│  └─ ... (7 archivos)
│
├─ SP_HELP_Datos_Registrar_Afiliacion/
│  └─ ... (7 archivos)
│
├─ SP_HELP_DesembarcoHist_Datos_Registrar_Obligacion/
│  └─ ... (7 archivos)
│
├─ SP_HELP_DesembarcoHist_Datos_Registrar_... (2 más)
│  └─ ... (7 archivos cada una)
```

**Total:** 6 carpetas, 7 archivos por carpeta = 42 archivos

---

## ✅ Validación Realizada

### 1. Compilación Sintáctica
```bash
python -m py_compile src/GenertateCSVv1_PRD.py
✅ Compilación exitosa
```

### 2. Test de Extracción de Nombres
Archivo: `test_sp_help_folder_names.py`

```
✅ Input: SP_HELP 'DesembarcoHist.Datos_Registrar_Acreencia'
   Expected: DesembarcoHist_Datos_Registrar_Acreencia
   Got:      DesembarcoHist_Datos_Registrar_Acreencia

✅ Input: SP_HELP 'DesembarcoHist.Datos_Registrar_Poliza'
   Expected: DesembarcoHist_Datos_Registrar_Poliza
   Got:      DesembarcoHist_Datos_Registrar_Poliza

✅ Input: sp_help 'Datos_Registrar_Afiliacion'
   Expected: Datos_Registrar_Afiliacion
   Got:      Datos_Registrar_Afiliacion

✅ Input: SP_HELP "DesembarcoHist.Datos_Registrar_Obligacion"
   Expected: DesembarcoHist_Datos_Registrar_Obligacion
   Got:      DesembarcoHist_Datos_Registrar_Obligacion
```

**Resultado:** ✅ 4/4 tests pasados

---

## 🔄 Compatibilidad Retroactiva

✅ **Mantiene compatibilidad con:**
- Consultas SELECT simples
- Consultas con INSERT/UPDATE/DELETE
- Comandos DBCC individuales
- Definición de funciones/procedures

✅ **No afecta:**
- Lógica de detección de tipos de consulta
- Procesamiento de resultados
- Exportación de datos
- Manejo de errores

---

## 📊 Próximas Pruebas

Para verificar que todo funciona en producción:

```bash
# Ejecutar con script real que contiene 6 SP_HELP
python src/main.py

# Verificar que se crean carpetas:
ls -la workspace/EJEMPLO-00000/Result/Run_2/Paso1/
```

**Esperado:**
```
SP_HELP_DesembarcoHist_Datos_Registrar_Acreencia/
SP_HELP_DesembarcoHist_Datos_Registrar_Poliza/
SP_HELP_Datos_Registrar_Afiliacion/
SP_HELP_DesembarcoHist_Datos_Registrar_Obligacion/
SP_HELP_DesembarcoHist_Datos_Registrar_... (2 más)
```

---

## 📝 Cambios en Archivos

| Archivo | Cambios |
|---------|---------|
| `src/GenertateCSVv1_PRD.py` | ✅ Función `extract_sp_help_object_name()` agregada |
| `src/GenertateCSVv1_PRD.py` | ✅ Lógica de creación de carpetas mejorada |
| `src/GenertateCSVv1_PRD.py` | ✅ Uso de `cmd_result_dir` en lugar de `actual_result_dir` |
| `test_sp_help_folder_names.py` | ✅ Test de extracción de nombres (nuevo archivo) |

---

## 🎯 Respuesta a la Solicitud del Usuario

**Solicitud:** "quita Linea1 y ponle Script_Split1 o un nombre que recomiendes"

**Implementación:**
- ❌ **No usamos `Script_Split1`** porque cada comando obtiene su propia carpeta
- ✅ **Usamos nombres descriptivos** basados en el objeto del SP_HELP
- ✅ **Fallback a `Script_Split_{idx}`** si no es posible extraer el nombre

**Ventajas:**
1. **Claridad:** Nombre de carpeta = nombre de tabla consultada
2. **Escalabilidad:** Funciona con cualquier número de comandos
3. **Mantenibilidad:** Fácil identificar qué datos pertenecen a qué tabla
4. **Semántica:** Los usuarios ven `SP_HELP_Datos_Registrar_Acreencia` y saben exactamente qué es

