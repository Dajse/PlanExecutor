#!/usr/bin/env python3
"""
🧪 DEMO: JIRA AI Project Creator - VB-00000
===========================================
Simulando creación de proyecto para un caso de actualización SQL
"""

import os
import yaml
import json
from datetime import datetime
from pathlib import Path

# Datos de ejemplo para VB-00000 - Caso de actualización
DEMO_TICKET_VB14967 = {
    "key": "VB-00000",
    "fields": {
        "summary": "Actualizar tabla de políticas en ambiente de producción - Cambio de estado masivo",
        "description": "Se requiere actualizar el estado de todas las pólizas vencidas en la tabla Polizas.Estado en el ambiente de producción. Cambiar estado de 'ACTIVA' a 'VENCIDA' para pólizas con fecha de vencimiento anterior a hoy. CRÍTICO: Incluir script de rollback.",
        "issuetype": {"name": "Change Request"},
        "priority": {"name": "High"},
        "assignee": {"displayName": "Ana López"},
        "reporter": {"displayName": "Carlos Mendoza"}, 
        "status": {"name": "Ready"},
        "labels": ["update", "produccion", "critico", "polizas", "rollback"],
        "components": [{"name": "Base de Datos"}, {"name": "Producción"}],
        "environment": "Producción - CRÍTICO",
        "created": "2026-02-27T08:30:00.000Z",
        "project": {"key": "VB"}
    }
}

class JiraDemoVB14967:
    def __init__(self):
        self.workspace_dir = Path("workspace")
        self.ai_config = self.load_demo_config()
        
    def load_demo_config(self):
        """Carga configuración de demostración"""
        return {
            "server_mapping": {
                "patterns": {
                    "desarrollo|desa|dev|test": {
                        "server": "ejemplosql-desa01.database.windows.net",
                        "database": "ejemplodb-desa01",
                        "environment": "desarrollo"
                    },
                    "certificacion|certi|cert|staging": {
                        "server": "ejemplosql-cert01.database.windows.net", 
                        "database": "ejemplodb-cert01",
                        "environment": "certificacion"
                    },
                    "produccion|prod|prd|production": {
                        "server": "ejemplosql-prod01.database.windows.net",
                        "database": "ejemplodb-prod01",
                        "environment": "produccion"
                    }
                },
                "default": {
                    "server": "ejemplosql-desa01.database.windows.net",
                    "database": "ejemplodb-desa01",
                    "environment": "desarrollo"
                }
            }
        }
    
    def extract_ticket_info(self, ticket_data):
        """Extrae información del ticket demo"""
        fields = ticket_data.get('fields', {})
        
        project_info = {
            'ticket_id': ticket_data['key'],
            'summary': fields.get('summary', ''),
            'description': fields.get('description', ''),
            'issue_type': fields.get('issuetype', {}).get('name', ''),
            'priority': fields.get('priority', {}).get('name', ''),
            'assignee': fields.get('assignee', {}).get('displayName', ''),
            'reporter': fields.get('reporter', {}).get('displayName', ''),
            'status': fields.get('status', {}).get('name', ''),
            'labels': fields.get('labels', []),
            'components': [comp['name'] for comp in fields.get('components', [])],
            'environment': fields.get('environment', ''),
            'created': fields.get('created', ''),
            'project_key': fields.get('project', {}).get('key', '')
        }
        
        return project_info
    
    def ai_analyze_ticket(self, project_info):
        """Análisis de IA del ticket demo"""
        print(f"🧠 Analizando ticket con IA...")
        
        # Combinar texto para análisis
        full_text = (
            project_info['summary'] + ' ' + 
            project_info['description'] + ' ' + 
            ' '.join(project_info['labels']) + ' ' + 
            project_info['issue_type']
        ).lower()
        
        # Detectar tipo de plan
        plan_type = self.detect_plan_type(full_text)
        server_info = self.detect_server_environment(full_text)
        complexity = self.assess_complexity(full_text, project_info)
        
        analysis = {
            'plan_type': plan_type,
            'server_info': server_info,
            'complexity': complexity,
            'keywords_found': self.find_keywords(full_text),
            'requires_rollback': self.check_rollback_needed(full_text)
        }
        
        print(f"📊 Tipo detectado: {analysis['plan_type']}")
        print(f"🖥️ Servidor sugerido: {analysis['server_info']['environment']}")
        print(f"⚡ Complejidad: {analysis['complexity']}")
        print(f"🔍 Keywords encontradas: {', '.join(analysis['keywords_found'])}")
        print(f"🔄 Requiere rollback: {'SÍ' if analysis['requires_rollback'] else 'NO'}")
        
        return analysis
    
    def detect_plan_type(self, text):
        """Detecta el tipo de plan basado en palabras clave"""
        patterns = {
            'sql_update': ['update', 'actualizar', 'modificar', 'cambiar', 'estado', 'masivo'],
            'sql_export': ['export', 'consulta', 'reporte', 'csv', 'datos', 'extraer'],
            'stored_procedures': ['sp_', 'procedure', 'procedimiento', 'funcion'],
            'data_migration': ['migrar', 'migration', 'mover', 'transferir']
        }
        
        scores = {}
        for plan_type, keywords in patterns.items():
            score = sum(1 for keyword in keywords if keyword in text)
            if score > 0:
                scores[plan_type] = score
        
        return max(scores, key=scores.get) if scores else 'generic'
    
    def detect_server_environment(self, text):
        """Detecta el servidor y ambiente"""
        patterns = self.ai_config['server_mapping']['patterns']
        
        for pattern, config in patterns.items():
            if any(word in text for word in pattern.split('|')):
                return config
        
        return self.ai_config['server_mapping']['default']
    
    def assess_complexity(self, text, project_info):
        """Evalúa la complejidad"""
        complexity_indicators = {
            'simple': ['consulta', 'select', 'simple', 'básico'],
            'medium': ['reporte', 'export', 'update', 'varios'],
            'complex': ['masivo', 'crítico', 'producción', 'procedure', 'rollback']
        }
        
        scores = {level: 0 for level in complexity_indicators}
        
        for level, keywords in complexity_indicators.items():
            scores[level] = sum(1 for keyword in keywords if keyword in text)
        
        # Factor adicional: prioridad alta
        if project_info.get('priority', '').lower() in ['high', 'highest', 'critical']:
            scores['complex'] += 2
        
        return max(scores, key=scores.get)
    
    def find_keywords(self, text):
        """Encuentra palabras clave relevantes"""
        keywords = ['update', 'actualizar', 'produccion', 'critico', 'rollback', 'masivo', 'polizas', 'estado']
        return [keyword for keyword in keywords if keyword in text]
    
    def check_rollback_needed(self, text):
        """Verifica si se necesita plan de rollback"""
        rollback_indicators = ['rollback', 'revert', 'deshacer', 'crítico', 'producción', 'masivo']
        return any(indicator in text for indicator in rollback_indicators)
    
    def generate_smart_plan(self, project_info, analysis):
        """Genera Plan.yml inteligente para UPDATE"""
        print(f"⚙️ Generando plan inteligente para UPDATE...")
        
        plan_data = {
            'TK': project_info['ticket_id'],
            'Pasos': {
                'PasoValidacion': [
                    {'Tipo': 'sql'},
                    {'Ejecutar': 'si'},
                    {'Servidor': analysis['server_info']['server']},
                    {'BaseDatos': analysis['server_info']['database']},
                    {'Ruta': '00_Validacion'},
                    {'TipoQuery': 'simplequery'},
                    {'SubtipoQuery': 'select'},
                    {'Archivos': 'All'},
                    {'Extension': 'csv'}
                ],
                'PasoUpdate': [
                    {'Tipo': 'sql'},
                    {'Ejecutar': 'si'},
                    {'Servidor': analysis['server_info']['server']},
                    {'BaseDatos': analysis['server_info']['database']},
                    {'Ruta': '01_Scripts'},
                    {'TipoQuery': 'multiquery'},
                    {'SubtipoQuery': 'noSelect'},
                    {'Archivos': 'All'},
                    {'Extension': 'sql'}
                ]
            }
        }
        
        # Añadir paso de rollback si es necesario
        if analysis['requires_rollback']:
            plan_data['Pasos']['PasoRevert'] = [
                {'Tipo': 'sql'},
                {'Ejecutar': 'no'},
                {'Servidor': analysis['server_info']['server']},
                {'BaseDatos': analysis['server_info']['database']},
                {'Ruta': '99_Revert'},
                {'TipoQuery': 'multiquery'},
                {'SubtipoQuery': 'noSelect'},
                {'Archivos': 'All'},
                {'Extension': 'sql'}
            ]
        
        return plan_data
    
    def create_project_demo(self):
        """Demostración completa de creación de proyecto VB-00000"""
        print(f"\n🚀 DEMO: JIRA AI PROJECT CREATOR - VB-00000")
        print(f"{'='*65}")
        print(f"🎭 Simulando creación de actualización SQL crítica en producción")
        print(f"")
        
        # Extraer información del ticket demo
        project_info = self.extract_ticket_info(DEMO_TICKET_VB14967)
        
        print(f"📋 Información del Ticket:")
        print(f"   🎯 ID: {project_info['ticket_id']}")
        print(f"   📝 Resumen: {project_info['summary']}")
        print(f"   📊 Tipo: {project_info['issue_type']}")
        print(f"   ⚡ Prioridad: {project_info['priority']}")
        print(f"   👤 Asignado: {project_info['assignee']}")
        print(f"   🏷️ Estado: {project_info['status']}")
        print(f"   🏷️ Labels: {', '.join(project_info['labels'])}")
        print(f"   🌍 Ambiente: {project_info['environment']}")
        print(f"")
        
        # Análisis con IA
        analysis = self.ai_analyze_ticket(project_info)
        print(f"")
        
        # Crear directorio del proyecto
        ticket_id = project_info['ticket_id']
        project_dir = self.workspace_dir / ticket_id
        project_dir.mkdir(parents=True, exist_ok=True)
        
        # Crear estructura de carpetas para UPDATE
        folders = ['00_Validacion', '01_Scripts', '99_Revert', 'Result']
        for folder in folders:
            (project_dir / folder).mkdir(exist_ok=True)
        
        print(f"📁 Estructura de carpetas creada para UPDATE:")
        for folder in folders:
            print(f"   ✓ {folder}/")
        print(f"")
        
        # Generar Plan.yml
        plan_data = self.generate_smart_plan(project_info, analysis)
        plan_file = project_dir / 'Plan.yml'
        
        with open(plan_file, 'w', encoding='utf-8') as f:
            yaml.dump(plan_data, f, default_flow_style=False, allow_unicode=True, indent=2)
        
        # Crear scripts SQL específicos
        self.create_sql_scripts(project_dir, project_info, analysis)
        
        # Crear README
        readme_content = f"""# {project_info['ticket_id']} - {project_info['summary']}

## ⚠️ ATENCIÓN: CAMBIO CRÍTICO EN PRODUCCIÓN

## 🎯 Análisis Automático (IA)
- **Tipo de Plan**: {analysis['plan_type'].replace('_', ' ').title()}
- **Complejidad**: {analysis['complexity'].title()}
- **Ambiente Objetivo**: {analysis['server_info']['environment'].title()}
- **Servidor**: {analysis['server_info']['server']}
- **Requiere Rollback**: {'SÍ' if analysis['requires_rollback'] else 'NO'}

## 📋 Información del Ticket
- **ID**: {project_info['ticket_id']}
- **Tipo**: {project_info['issue_type']}
- **Prioridad**: {project_info['priority']} ⚠️
- **Asignado**: {project_info['assignee']}
- **Estado**: {project_info['status']}
- **Etiquetas**: {', '.join(project_info['labels'])}
- **Ambiente**: {project_info['environment']}

## 📝 Descripción
{project_info['description']}

## 🚀 Ejecución SEGURA
```bash
# 1. SIEMPRE validar primero
python src/main.py --plan Plan.yml --paso PasoValidacion

# 2. Revisar resultados en 00_Validacion/

# 3. Solo si validation es OK, ejecutar update
python src/main.py --plan Plan.yml --paso PasoUpdate

# 4. En caso de error, ejecutar rollback
python src/main.py --plan Plan.yml --paso PasoRevert
```

## 📁 Estructura del Proyecto
- `00_Validacion/`: Scripts de validación previa
- `01_Scripts/`: Scripts UPDATE principales ⚠️
- `99_Revert/`: Scripts de ROLLBACK 🔄
- `Result/`: Reportes de ejecución

## ⚠️ PRECAUCIONES CRÍTICAS
- **AMBIENTE**: {analysis['server_info']['environment'].upper()}
- **BACKUP**: Crear backup antes de ejecutar
- **VALIDACIÓN**: Ejecutar validación obligatoriamente
- **ROLLBACK**: Scripts preparados para revertir
- **HORARIO**: Ejecutar en ventana de mantenimiento

---
*Generado automáticamente con máxima seguridad - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*
"""
        
        readme_file = project_dir / 'README.md'
        with open(readme_file, 'w', encoding='utf-8') as f:
            f.write(readme_content)
        
        print(f"📄 Archivos generados:")
        print(f"   ✓ Plan.yml - Plan de ejecución con rollback")
        print(f"   ✓ README.md - Documentación crítica") 
        print(f"   ✓ 00_Validacion/ - Scripts de validación")
        print(f"   ✓ 01_Scripts/ - Scripts UPDATE")
        print(f"   ✓ 99_Revert/ - Scripts ROLLBACK")
        print(f"")
        
        print(f"✅ PROYECTO CRÍTICO CREADO EXITOSAMENTE!")
        print(f"📂 Ubicación: {project_dir}")
        print(f"⚠️  VALIDAR ANTES DE EJECUTAR EN PRODUCCIÓN")
        print(f"")
        
        return project_dir
    
    def create_sql_scripts(self, project_dir, project_info, analysis):
        """Crea scripts SQL específicos para el caso de UPDATE"""
        
        # Script de validación
        validation_script = f"""-- VALIDACIÓN PREVIA - {project_info['ticket_id']}
-- Descripción: {project_info['summary']}
-- Ambiente: {analysis['server_info']['environment']}
-- CRÍTICO: Revisar estos resultados antes de proceder

-- 1. Contar pólizas que se van a actualizar
SELECT 
    'POLIZAS_A_ACTUALIZAR' AS Validacion,
    COUNT(*) AS Cantidad,
    GETDATE() AS FechaValidacion
FROM Polizas.Estado 
WHERE Estado = 'ACTIVA' 
  AND FechaVencimiento < GETDATE();

-- 2. Muestra detallada de algunas pólizas (primeras 10)
SELECT TOP 10
    NumeroPoliza,
    Estado,
    FechaVencimiento,
    DATEDIFF(DAY, FechaVencimiento, GETDATE()) AS DiasVencida
FROM Polizas.Estado 
WHERE Estado = 'ACTIVA' 
  AND FechaVencimiento < GETDATE()
ORDER BY FechaVencimiento ASC;

-- 3. Verificar integridad antes del cambio
SELECT 
    Estado,
    COUNT(*) as Cantidad
FROM Polizas.Estado 
GROUP BY Estado
ORDER BY Estado;
"""
        
        validation_file = project_dir / '00_Validacion' / '001_validar_polizas.sql'
        with open(validation_file, 'w', encoding='utf-8') as f:
            f.write(validation_script)
        
        # Script de UPDATE principal
        update_script = f"""-- UPDATE MASIVO - {project_info['ticket_id']}
-- Descripción: {project_info['summary']}
-- Ambiente: {analysis['server_info']['environment']}
-- ⚠️ CRÍTICO: Solo ejecutar después de validación

BEGIN TRANSACTION;

-- Crear tabla de backup antes del update
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'Estado_Backup_{project_info["ticket_id"].replace("-", "_")}')
BEGIN
    SELECT *
    INTO Polizas.Estado_Backup_{project_info["ticket_id"].replace("-", "_")}
    FROM Polizas.Estado
    WHERE Estado = 'ACTIVA' 
      AND FechaVencimiento < GETDATE();
    
    PRINT 'Backup creado: ' + CAST(@@ROWCOUNT AS VARCHAR(10)) + ' registros';
END

-- UPDATE principal
DECLARE @RegistrosAfectados INT;

UPDATE Polizas.Estado 
SET Estado = 'VENCIDA',
    FechaActualizacion = GETDATE(),
    UsuarioActualizacion = SYSTEM_USER,
    ComentarioActualizacion = 'Actualización masiva por {project_info["ticket_id"]}'
WHERE Estado = 'ACTIVA' 
  AND FechaVencimiento < GETDATE();

SET @RegistrosAfectados = @@ROWCOUNT;

PRINT 'Registros actualizados: ' + CAST(@RegistrosAfectados AS VARCHAR(10));

-- Validación post-update
IF @RegistrosAfectados > 0
BEGIN
    PRINT 'UPDATE ejecutado correctamente';
    COMMIT TRANSACTION;
END
ELSE
BEGIN
    PRINT 'No se encontraron registros para actualizar';
    ROLLBACK TRANSACTION;
END
"""
        
        update_file = project_dir / '01_Scripts' / '001_update_polizas_vencidas.sql'
        with open(update_file, 'w', encoding='utf-8') as f:
            f.write(update_script)
        
        # Script de ROLLBACK
        rollback_script = f"""-- ROLLBACK - {project_info['ticket_id']}
-- Descripción: Revertir cambios del update masivo
-- Ambiente: {analysis['server_info']['environment']}
-- 🔄 ROLLBACK: Usar solo en caso de ERROR

BEGIN TRANSACTION;

-- Verificar que existe el backup
IF EXISTS (SELECT * FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'Estado_Backup_{project_info["ticket_id"].replace("-", "_")}')
BEGIN
    PRINT 'Iniciando rollback desde backup...';
    
    -- Restaurar estado original desde backup
    UPDATE p
    SET Estado = b.Estado,
        FechaActualizacion = GETDATE(),
        UsuarioActualizacion = SYSTEM_USER + '_ROLLBACK',
        ComentarioActualizacion = 'ROLLBACK de {project_info["ticket_id"]} - ' + CAST(GETDATE() AS VARCHAR(25))
    FROM Polizas.Estado p
    INNER JOIN Polizas.Estado_Backup_{project_info["ticket_id"].replace("-", "_")} b 
        ON p.NumeroPoliza = b.NumeroPoliza;
    
    PRINT 'Registros restaurados: ' + CAST(@@ROWCOUNT AS VARCHAR(10));
    
    COMMIT TRANSACTION;
    PRINT 'ROLLBACK completado exitosamente';
END
ELSE
BEGIN
    PRINT 'ERROR: No se encontró tabla de backup';
    ROLLBACK TRANSACTION;
END

-- Cleaning: Eliminar tabla de backup (comentar si se quiere conservar)
-- DROP TABLE Polizas.Estado_Backup_{project_info["ticket_id"].replace("-", "_")};
"""
        
        rollback_file = project_dir / '99_Revert' / '001_rollback_polizas.sql'
        with open(rollback_file, 'w', encoding='utf-8') as f:
            f.write(rollback_script)

def main():
    print("🤖 DEMO: JIRA AI PROJECT CREATOR - VB-00000")
    print("="*65)
    print("Simulando UPDATE CRÍTICO en PRODUCCIÓN con IA")
    print("Ticket: Actualización masiva de pólizas vencidas")
    print("")
    
    creator = JiraDemoVB14967()
    project_dir = creator.create_project_demo()
    
    print("🎉 Demo VB-00000 completada exitosamente!")
    print(f"💼 Proyecto crítico creado en: {project_dir}")
    print("")
    print("⚠️  RECUERDA: Este es un cambio en PRODUCCIÓN")
    print("🔍 SIEMPRE validar antes de ejecutar")
    print("🔄 Rollback preparado en caso de problemas")

if __name__ == "__main__":
    main()