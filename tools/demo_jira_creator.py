#!/usr/bin/env python3
"""
🧪 DEMO: JIRA AI Project Creator
===============================
Demostración de la funcionalidad sin conectar a Jira real
Simula la creación de un proyecto basado en datos de ejemplo
"""

import os
import yaml
import json
from datetime import datetime
from pathlib import Path

# Datos de ejemplo simulando un ticket de Jira
DEMO_TICKET = {
    "key": "VB-12345",
    "fields": {
        "summary": "Exportar datos de ventas mensuales a CSV para el área de marketing",
        "description": "Necesitamos consultar las ventas del último mes en el ambiente de certificación y generar un reporte en CSV para análisis de marketing.",
        "issuetype": {"name": "Task"},
        "priority": {"name": "Medium"},
        "assignee": {"displayName": "Juan Pérez"},
        "reporter": {"displayName": "María García"},
        "status": {"name": "In Progress"},
        "labels": ["reporte", "ventas", "marketing", "certificacion"],
        "components": [{"name": "Reportes"}],
        "environment": "Certificación",
        "created": "2026-02-27T10:00:00.000Z",
        "project": {"key": "VB"}
    }
}

class JiraDemoCreator:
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
                    "produccion|prod|prd": {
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
            'keywords_found': self.find_keywords(full_text)
        }
        
        print(f"📊 Tipo detectado: {analysis['plan_type']}")
        print(f"🖥️ Servidor sugerido: {analysis['server_info']['environment']}")
        print(f"⚡ Complejidad: {analysis['complexity']}")
        print(f"🔍 Keywords encontradas: {', '.join(analysis['keywords_found'])}")
        
        return analysis
    
    def detect_plan_type(self, text):
        """Detecta el tipo de plan basado en palabras clave"""
        patterns = {
            'sql_export': ['export', 'consulta', 'reporte', 'csv', 'datos', 'extraer'],
            'sql_update': ['update', 'insert', 'delete', 'modificar', 'actualizar'],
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
            'medium': ['reporte', 'export', 'multiple', 'varios'],
            'complex': ['migración', 'crítico', 'procedure', 'complejo']
        }
        
        scores = {level: 0 for level in complexity_indicators}
        
        for level, keywords in complexity_indicators.items():
            scores[level] = sum(1 for keyword in keywords if keyword in text)
        
        return max(scores, key=scores.get)
    
    def find_keywords(self, text):
        """Encuentra palabras clave relevantes"""
        keywords = ['export', 'consulta', 'reporte', 'csv', 'certificacion', 'ventas', 'marketing']
        return [keyword for keyword in keywords if keyword in text]
    
    def generate_smart_plan(self, project_info, analysis):
        """Genera Plan.yml inteligente"""
        print(f"⚙️ Generando plan inteligente...")
        
        plan_data = {
            'TK': project_info['ticket_id'],
            'Pasos': {
                'Paso1': [
                    {'Tipo': 'sql'},
                    {'Ejecutar': 'si'},
                    {'Servidor': analysis['server_info']['server']},
                    {'BaseDatos': analysis['server_info']['database']},
                    {'Ruta': '01_Scripts'},
                    {'TipoQuery': 'simplequery'},
                    {'SubtipoQuery': 'select'},
                    {'Archivos': 'All'},
                    {'Extension': 'csv'}
                ],
                'Paso2': [
                    {'Tipo': 'python'},
                    {'Ejecutar': 'si'},
                    {'Script': 'src/GenertateCSVv1_PRD.py'},
                    {'Argumentos': '--format csv --export'}
                ]
            }
        }
        
        return plan_data
    
    def create_project_demo(self):
        """Demostración completa de creación de proyecto"""
        print(f"\n🚀 DEMO: JIRA AI PROJECT CREATOR")
        print(f"{'='*60}")
        print(f"🎭 Simulando creación desde ticket: {DEMO_TICKET['key']}")
        print(f"")
        
        # Extraer información del ticket demo
        project_info = self.extract_ticket_info(DEMO_TICKET)
        
        print(f"📋 Información del Ticket:")
        print(f"   🎯 ID: {project_info['ticket_id']}")
        print(f"   📝 Resumen: {project_info['summary']}")
        print(f"   📊 Tipo: {project_info['issue_type']}")
        print(f"   ⚡ Prioridad: {project_info['priority']}")
        print(f"   👤 Asignado: {project_info['assignee']}")
        print(f"   🏷️ Estado: {project_info['status']}")
        print(f"   🏷️ Labels: {', '.join(project_info['labels'])}")
        print(f"")
        
        # Análisis con IA
        analysis = self.ai_analyze_ticket(project_info)
        print(f"")
        
        # Crear directorio del proyecto
        ticket_id = project_info['ticket_id']
        project_dir = self.workspace_dir / ticket_id
        project_dir.mkdir(parents=True, exist_ok=True)
        
        # Crear estructura de carpetas
        folders = ['01_Scripts', '02_Export', 'Result']
        for folder in folders:
            (project_dir / folder).mkdir(exist_ok=True)
        
        print(f"📁 Estructura de carpetas creada:")
        for folder in folders:
            print(f"   ✓ {folder}/")
        print(f"")
        
        # Generar Plan.yml
        plan_data = self.generate_smart_plan(project_info, analysis)
        plan_file = project_dir / 'Plan.yml'
        
        with open(plan_file, 'w', encoding='utf-8') as f:
            yaml.dump(plan_data, f, default_flow_style=False, allow_unicode=True, indent=2)
        
        # Crear README
        readme_content = f"""# {project_info['ticket_id']} - {project_info['summary']}

## 🎯 Análisis Automático (IA)
- **Tipo de Plan**: {analysis['plan_type'].replace('_', ' ').title()}
- **Complejidad**: {analysis['complexity'].title()}
- **Ambiente Objetivo**: {analysis['server_info']['environment'].title()}
- **Servidor**: {analysis['server_info']['server']}

## 📋 Información del Ticket
- **ID**: {project_info['ticket_id']}
- **Tipo**: {project_info['issue_type']}
- **Prioridad**: {project_info['priority']}
- **Asignado**: {project_info['assignee']}
- **Estado**: {project_info['status']}
- **Etiquetas**: {', '.join(project_info['labels'])}

## 🚀 Ejecución
```bash
python src/main.py --proyecto {project_info['ticket_id']}
```

## 📁 Estructura Generada
- `01_Scripts/`: Scripts SQL de consulta
- `02_Export/`: Archivos CSV generados  
- `Result/`: Reportes de ejecución

---
*Demo generado automáticamente - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*
"""
        
        readme_file = project_dir / 'README.md'
        with open(readme_file, 'w', encoding='utf-8') as f:
            f.write(readme_content)
        
        # Crear script SQL de ejemplo
        sql_example = f"""-- Script generado automáticamente para {project_info['ticket_id']}
-- Descripción: {project_info['summary']}
-- Ambiente: {analysis['server_info']['environment']}

-- Consulta de ventas mensuales
SELECT 
    YEAR(FechaVenta) AS Año,
    MONTH(FechaVenta) AS Mes,
    COUNT(*) AS TotalVentas,
    SUM(MontoTotal) AS MontoTotal,
    AVG(MontoTotal) AS PromedioVenta
FROM Ventas.Transacciones
WHERE FechaVenta >= DATEADD(MONTH, -1, GETDATE())
    AND FechaVenta < GETDATE()
GROUP BY YEAR(FechaVenta), MONTH(FechaVenta)
ORDER BY Año DESC, Mes DESC;

-- Detalle por producto
SELECT 
    p.NombreProducto,
    COUNT(v.IdVenta) AS CantidadVentas,
    SUM(v.MontoTotal) AS MontoTotal
FROM Ventas.Transacciones v
INNER JOIN Productos.Catalogo p ON v.IdProducto = p.IdProducto
WHERE v.FechaVenta >= DATEADD(MONTH, -1, GETDATE())
GROUP BY p.NombreProducto
ORDER BY MontoTotal DESC;
"""
        
        sql_file = project_dir / '01_Scripts' / '001_consulta_ventas.sql'
        with open(sql_file, 'w', encoding='utf-8') as f:
            f.write(sql_example)
        
        print(f"📄 Archivos generados:")
        print(f"   ✓ Plan.yml - Plan de ejecución optimizado")
        print(f"   ✓ README.md - Documentación completa") 
        print(f"   ✓ 01_Scripts/001_consulta_ventas.sql - Script SQL de ejemplo")
        print(f"")
        
        print(f"✅ PROYECTO CREADO EXITOSAMENTE!")
        print(f"📂 Ubicación: {project_dir}")
        print(f"🚀 Para ejecutar: python src/main.py --proyecto {project_info['ticket_id']}")
        print(f"")
        
        return project_dir

def main():
    print("🤖 DEMOSTRACIÓN: JIRA AI PROJECT CREATOR")
    print("="*60)
    print("Esta demo simula la creación de un proyecto desde Jira")
    print("usando análisis de IA sin conectar a Jira real.")
    print("")
    
    creator = JiraDemoCreator()
    project_dir = creator.create_project_demo()
    
    print("🎉 Demo completada exitosamente!")
    print(f"El proyecto de demo se creó en: {project_dir}")

if __name__ == "__main__":
    main()