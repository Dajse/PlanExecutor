#!/usr/bin/env python3
"""
🧪 DEMO SIMPLE: VB-00000 - Update Crítico en Producción
========================================================
Demo simplificado sin dependencias externas
"""

import os
from datetime import datetime
from pathlib import Path

def create_vb14967_demo():
    """Crea proyecto VB-00000 de forma simplificada"""
    
    print("🚀 DEMO: CREANDO PROYECTO VB-00000")
    print("="*50)
    print("🎯 Ticket: Actualizar pólizas vencidas en PRODUCCIÓN")
    print("🤖 IA detecta: sql_update + rollback necesario")
    print("")
    
    # Crear directorio
    workspace_dir = Path("workspace")
    project_dir = workspace_dir / "VB-00000"
    project_dir.mkdir(parents=True, exist_ok=True)
    
    print("📊 ANÁLISIS DE IA:")
    print("   🎯 Tipo: sql_update (detecta 'actualizar', 'masivo')")
    print("   🖥️ Servidor: producción (detecta 'producción')")
    print("   ⚡ Complejidad: complex (detecta 'crítico', 'masivo')")
    print("   🔄 Rollback: SÍ (detecta 'rollback', 'crítico')")
    print("")
    
    # Crear carpetas
    folders = ['00_Validacion', '01_Scripts', '99_Revert', 'Result']
    for folder in folders:
        (project_dir / folder).mkdir(exist_ok=True)
    
    print("📁 Estructura creada:")
    for folder in folders:
        print(f"   ✓ {folder}/")
    print("")
    
    # Plan.yml optimizado por IA
    plan_content = """TK: VB-00000

Pasos:
  PasoValidacion:
    - Tipo: sql
    - Ejecutar: si
    - Servidor: ejemplosql-prod01.database.windows.net
    - BaseDatos: ejemplodb-prod01
    - Ruta: 00_Validacion
    - TipoQuery: simplequery
    - SubtipoQuery: select
    - Archivos: All
    - Extension: csv
    
  PasoUpdate:
    - Tipo: sql
    - Ejecutar: si
    - Servidor: ejemplosql-prod01.database.windows.net
    - BaseDatos: ejemplodb-prod01
    - Ruta: 01_Scripts
    - TipoQuery: multiquery
    - SubtipoQuery: noSelect
    - Archivos: All
    - Extension: sql
    
  PasoRevert:
    - Tipo: sql
    - Ejecutar: no
    - Servidor: ejemplosql-prod01.database.windows.net
    - BaseDatos: ejemplodb-prod01
    - Ruta: 99_Revert
    - TipoQuery: multiquery
    - SubtipoQuery: noSelect
    - Archivos: All
    - Extension: sql
"""
    
    # Crear Plan.yml
    plan_file = project_dir / 'Plan.yml'
    with open(plan_file, 'w', encoding='utf-8') as f:
        f.write(plan_content)
    
    # Script de validación
    validation_sql = """-- VALIDACIÓN PREVIA VB-00000
-- Actualizar pólizas vencidas - PRODUCCIÓN
-- ⚠️ CRÍTICO: Revisar estos resultados antes de proceder

-- Contar pólizas que se van a actualizar
SELECT 
    'POLIZAS_A_ACTUALIZAR' AS Validacion,
    COUNT(*) AS Cantidad,
    GETDATE() AS FechaValidacion
FROM Polizas.Estado 
WHERE Estado = 'ACTIVA' 
  AND FechaVencimiento < GETDATE();

-- Muestra detallada (primeras 10)
SELECT TOP 10
    NumeroPoliza,
    Estado,
    FechaVencimiento,
    DATEDIFF(DAY, FechaVencimiento, GETDATE()) AS DiasVencida
FROM Polizas.Estado 
WHERE Estado = 'ACTIVA' 
  AND FechaVencimiento < GETDATE()
ORDER BY FechaVencimiento ASC;
"""
    
    validation_file = project_dir / '00_Validacion' / '001_validar_polizas.sql'
    with open(validation_file, 'w', encoding='utf-8') as f:
        f.write(validation_sql)
    
    # Script UPDATE principal
    update_sql = """-- UPDATE MASIVO VB-00000
-- Cambiar estado de pólizas vencidas
-- ⚠️ PRODUCCIÓN - Solo ejecutar después de validación

BEGIN TRANSACTION;

-- Backup antes del update
SELECT *
INTO Polizas.Estado_Backup_VB14967
FROM Polizas.Estado
WHERE Estado = 'ACTIVA' 
  AND FechaVencimiento < GETDATE();

PRINT 'Backup creado: ' + CAST(@@ROWCOUNT AS VARCHAR(10)) + ' registros';

-- UPDATE principal
UPDATE Polizas.Estado 
SET Estado = 'VENCIDA',
    FechaActualizacion = GETDATE(),
    UsuarioActualizacion = SYSTEM_USER,
    ComentarioActualizacion = 'Actualización masiva VB-00000'
WHERE Estado = 'ACTIVA' 
  AND FechaVencimiento < GETDATE();

PRINT 'Registros actualizados: ' + CAST(@@ROWCOUNT AS VARCHAR(10));

COMMIT TRANSACTION;
"""
    
    update_file = project_dir / '01_Scripts' / '001_update_polizas.sql'
    with open(update_file, 'w', encoding='utf-8') as f:
        f.write(update_sql)
    
    # Script ROLLBACK
    rollback_sql = """-- ROLLBACK VB-00000
-- Revertir update de pólizas
-- 🔄 Solo usar en caso de ERROR

BEGIN TRANSACTION;

-- Restaurar desde backup
UPDATE p
SET Estado = b.Estado,
    FechaActualizacion = GETDATE(),
    UsuarioActualizacion = SYSTEM_USER + '_ROLLBACK',
    ComentarioActualizacion = 'ROLLBACK VB-00000'
FROM Polizas.Estado p
INNER JOIN Polizas.Estado_Backup_VB14967 b 
    ON p.NumeroPoliza = b.NumeroPoliza;

PRINT 'Registros restaurados: ' + CAST(@@ROWCOUNT AS VARCHAR(10));

COMMIT TRANSACTION;
-- DROP TABLE Polizas.Estado_Backup_VB14967;
"""
    
    rollback_file = project_dir / '99_Revert' / '001_rollback_polizas.sql'
    with open(rollback_file, 'w', encoding='utf-8') as f:
        f.write(rollback_sql)
    
    # README con documentación de IA
    readme = f"""# VB-00000 - Actualizar pólizas vencidas en PRODUCCIÓN

## ⚠️ CAMBIO CRÍTICO EN PRODUCCIÓN

## 🎯 Análisis Automático (IA)
- **Tipo**: sql_update (detectó: 'actualizar', 'masivo')
- **Servidor**: Producción (detectó: 'producción') 
- **Complejidad**: Complex (detectó: 'crítico', 'masivo')
- **Rollback**: SÍ (detectó: 'rollback', 'crítico')

## 📋 Información del Ticket
- **ID**: VB-00000
- **Tipo**: Change Request
- **Prioridad**: High ⚠️
- **Ambiente**: PRODUCCIÓN

## 🚀 Ejecución SEGURA
```bash
# 1. VALIDAR SIEMPRE PRIMERO
python src/main.py --plan Plan.yml --paso PasoValidacion

# 2. Revisar resultados en 00_Validacion/

# 3. Si validación OK, ejecutar update  
python src/main.py --plan Plan.yml --paso PasoUpdate

# 4. En caso de error, ROLLBACK
python src/main.py --plan Plan.yml --paso PasoRevert
```

## 📁 Estructura (Generada por IA)
- `00_Validacion/`: Validación previa obligatoria
- `01_Scripts/`: UPDATE masivo 
- `99_Revert/`: ROLLBACK automático
- `Result/`: Reportes de ejecución

## ⚠️ PRECAUCIONES
- **AMBIENTE**: PRODUCCIÓN
- **BACKUP**: Automático en scripts
- **VALIDACIÓN**: Obligatoria
- **ROLLBACK**: Preparado

*Generado por IA - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*
"""
    
    readme_file = project_dir / 'README.md'
    with open(readme_file, 'w', encoding='utf-8') as f:
        f.write(readme)
    
    print("📄 Archivos generados por IA:")
    print("   ✓ Plan.yml - 3 pasos: Validación → Update → Rollback")
    print("   ✓ 00_Validacion/001_validar_polizas.sql")
    print("   ✓ 01_Scripts/001_update_polizas.sql") 
    print("   ✓ 99_Revert/001_rollback_polizas.sql")
    print("   ✓ README.md - Documentación crítica")
    print("")
    
    print("✅ PROYECTO VB-00000 CREADO!")
    print(f"📂 Ubicación: {project_dir}")
    print("⚠️  IA detectó que es CRÍTICO → Rollback incluido")
    print("")
    
    return project_dir

def main():
    print("🤖 DEMO: JIRA AI - CASO COMPLEJO")
    print("Simulando: UPDATE masivo en PRODUCCIÓN")
    print("IA analiza y crea plan con rollback automático")
    print("")
    
    project_dir = create_vb14967_demo()
    
    print("🎉 DEMO COMPLETADA!")
    print("")
    print("🧠 LA IA DETECTÓ:")
    print("• Tipo: sql_update (palabras: actualizar, masivo)")
    print("• Ambiente: producción (palabra: producción)")  
    print("• Crítico: SÍ (prioridad High + palabras críticas)")
    print("• Rollback: SÍ (detectó necesidad de reversión)")
    print("")
    print("📋 PLAN GENERADO:")
    print("• Paso 1: Validación obligatoria")
    print("• Paso 2: Update con backup automático") 
    print("• Paso 3: Rollback preparado")
    print("")
    print(f"🚀 Para ejecutar: cd {project_dir} && python ../../src/main.py --plan Plan.yml")

if __name__ == "__main__":
    main()