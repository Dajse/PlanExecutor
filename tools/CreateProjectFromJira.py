#!/usr/bin/env python3
"""
🤖 JIRA AI PROJECT CREATOR - PlanExecutor v2.0
================================================
Script inteligente para crear proyectos PlanExecutor desde tickets de Jira
Utiliza IA para análisis automático y generación de planes optimizados

Funcionalidades:
- Extracción automática de información de tickets Jira
- Detección inteligente del tipo de plan necesario
- Generación automática de Plan.yml optimizado
- Sugerencia de servidores basada en contenido del ticket
- Creación de estructura de carpetas personalizada
"""

import os
import yaml
import requests
import json
import argparse
import re
from datetime import datetime
from pathlib import Path
import sys

class JiraAIProjectCreator:
    def __init__(self, jira_url, username, api_token):
        self.jira_url = jira_url.rstrip('/')
        self.auth = (username, api_token)
        self.workspace_dir = Path("workspace")
        self.templates_file = Path("tools/jira_ai_templates.json")
        
        # Cargar templates de configuración
        self.load_ai_templates()
        
        print(f"🔗 Conectado a: {self.jira_url}")
        print(f"👤 Usuario: {username}")
        
    def load_ai_templates(self):
        """Carga los templates de IA para análisis automático"""
        try:
            if self.templates_file.exists():
                with open(self.templates_file, 'r', encoding='utf-8') as f:
                    self.ai_config = json.load(f)
            else:
                # Configuración por defecto si no existe el archivo
                self.ai_config = self.get_default_config()
        except Exception as e:
            print(f"⚠️ Error cargando templates: {e}")
            self.ai_config = self.get_default_config()
    
    def get_default_config(self):
        """Configuración por defecto para el análisis de IA"""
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
    
    def get_jira_ticket(self, ticket_id):
        """Obtiene información detallada de un ticket de Jira"""
        url = f"{self.jira_url}/rest/api/3/issue/{ticket_id}"
        
        try:
            print(f"🔍 Obteniendo datos del ticket {ticket_id}...")
            response = requests.get(url, auth=self.auth, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            print(f"✅ Datos obtenidos exitosamente")
            return data
            
        except requests.exceptions.RequestException as e:
            if hasattr(e.response, 'status_code'):
                if e.response.status_code == 404:
                    print(f"❌ Ticket {ticket_id} no encontrado")
                elif e.response.status_code == 401:
                    print(f"❌ Credenciales incorrectas")
                else:
                    print(f"❌ Error HTTP {e.response.status_code}")
            else:
                print(f"❌ Error de conexión: {e}")
            return None
    
    def extract_ticket_info(self, ticket_data):
        """Extrae información relevante del ticket para análisis de IA"""
        if not ticket_data:
            return None
            
        fields = ticket_data.get('fields', {})
        
        # Extraer descripción de forma segura
        description = ""
        if fields.get('description'):
            if isinstance(fields['description'], dict):
                # Formato ADF (Atlassian Document Format)
                description = self.extract_text_from_adf(fields['description'])
            else:
                description = str(fields['description'])
        
        project_info = {
            'ticket_id': ticket_data['key'],
            'summary': fields.get('summary', ''),
            'description': description,
            'issue_type': fields.get('issuetype', {}).get('name', ''),
            'priority': fields.get('priority', {}).get('name', ''),
            'assignee': self.safe_get_user(fields.get('assignee')),
            'reporter': self.safe_get_user(fields.get('reporter')),
            'status': fields.get('status', {}).get('name', ''),
            'labels': fields.get('labels', []),
            'components': [comp['name'] for comp in fields.get('components', [])],
            'environment': fields.get('environment', ''),
            'created': fields.get('created', ''),
            'updated': fields.get('updated', ''),
            'project_key': fields.get('project', {}).get('key', '')
        }
        
        return project_info
    
    def safe_get_user(self, user_field):
        """Extrae nombre de usuario de forma segura"""
        if user_field and isinstance(user_field, dict):
            return user_field.get('displayName', user_field.get('name', ''))
        return ''
    
    def extract_text_from_adf(self, adf_content):
        """Extrae texto plano de formato ADF de Jira"""
        def extract_recursive(obj):
            if isinstance(obj, dict):
                if obj.get('type') == 'text':
                    return obj.get('text', '')
                elif 'content' in obj:
                    return ' '.join(extract_recursive(item) for item in obj['content'])
            elif isinstance(obj, list):
                return ' '.join(extract_recursive(item) for item in obj)
            return ''
        
        return extract_recursive(adf_content)
    
    def ai_analyze_ticket(self, project_info):
        """Análisis inteligente del ticket para determinar tipo de plan"""
        print(f"🧠 Analizando ticket con IA...")
        
        # Combinar todo el texto relevante
        full_text = (
            project_info['summary'] + ' ' + 
            project_info['description'] + ' ' + 
            ' '.join(project_info['labels']) + ' ' + 
            project_info['issue_type']
        ).lower()
        
        # Análisis de patrones para detectar tipo de trabajo
        analysis = {
            'plan_type': self.detect_plan_type(full_text),
            'server_info': self.detect_server_environment(full_text),
            'complexity': self.assess_complexity(full_text, project_info),
            'suggested_steps': self.suggest_execution_steps(full_text)
        }
        
        print(f"📊 Tipo detectado: {analysis['plan_type']}")
        print(f"🖥️ Servidor sugerido: {analysis['server_info']['environment']}")
        print(f"⚡ Complejidad: {analysis['complexity']}")
        
        return analysis
    
    def detect_plan_type(self, text):
        """Detecta el tipo de plan basado en palabras clave"""
        patterns = {
            'sql_export': ['export', 'consulta', 'reporte', 'select', 'csv', 'datos', 'extraer'],
            'sql_update': ['update', 'insert', 'delete', 'modificar', 'actualizar', 'cambiar'],
            'stored_procedures': ['sp_', 'procedure', 'procedimiento', 'funcion', 'function'],
            'data_migration': ['migrar', 'migration', 'mover', 'transferir', 'importar'],
            'maintenance': ['mantenimiento', 'optimizar', 'limpiar', 'índice', 'reorganizar'],
            'python_script': ['python', 'script', 'automatizar', 'proceso', 'batch']
        }
        
        scores = {}
        for plan_type, keywords in patterns.items():
            score = sum(1 for keyword in keywords if keyword in text)
            if score > 0:
                scores[plan_type] = score
        
        return max(scores, key=scores.get) if scores else 'generic'
    
    def detect_server_environment(self, text):
        """Detecta el servidor y ambiente objetivo"""
        server_patterns = self.ai_config['server_mapping']['patterns']
        
        for pattern, config in server_patterns.items():
            if re.search(pattern, text):
                return config
        
        return self.ai_config['server_mapping']['default']
    
    def assess_complexity(self, text, project_info):
        """Evalúa la complejidad del trabajo"""
        complexity_indicators = {
            'simple': ['consulta', 'select', 'simple', 'básico'],
            'medium': ['update', 'insert', 'multiple', 'varios'],
            'complex': ['migración', 'múltiple', 'complejo', 'crítico', 'procedure']
        }
        
        scores = {level: 0 for level in complexity_indicators}
        
        for level, keywords in complexity_indicators.items():
            scores[level] = sum(1 for keyword in keywords if keyword in text)
        
        # Factor adicional: prioridad del ticket
        if project_info.get('priority', '').lower() in ['high', 'highest', 'alta', 'crítica']:
            scores['complex'] += 2
        
        return max(scores, key=scores.get)
    
    def suggest_execution_steps(self, text):
        """Sugiere pasos de ejecución basado en el análisis"""
        steps = []
        
        if any(word in text for word in ['validar', 'verificar', 'check']):
            steps.append('validation')
        
        if any(word in text for word in ['backup', 'respaldo', 'copia']):
            steps.append('backup')
        
        steps.append('main_execution')
        
        if any(word in text for word in ['verificar', 'comprobar', 'validar resultado']):
            steps.append('verification')
        
        if any(word in text for word in ['rollback', 'revert', 'deshacer']):
            steps.append('rollback_plan')
        
        return steps
    
    def generate_smart_plan(self, project_info, analysis):
        """Genera un Plan.yml inteligente basado en el análisis"""
        print(f"⚙️ Generando plan inteligente...")
        
        plan_data = {
            'TK': project_info['ticket_id'],
            'Pasos': {}
        }
        
        # Generar pasos según el tipo detectado
        if analysis['plan_type'] == 'sql_export':
            self.add_export_steps(plan_data, analysis)
        elif analysis['plan_type'] == 'sql_update':
            self.add_update_steps(plan_data, analysis)
        elif analysis['plan_type'] == 'stored_procedures':
            self.add_procedure_steps(plan_data, analysis)
        elif analysis['plan_type'] == 'data_migration':
            self.add_migration_steps(plan_data, analysis)
        elif analysis['plan_type'] == 'python_script':
            self.add_python_steps(plan_data, analysis)
        else:
            self.add_generic_steps(plan_data, analysis)
        
        return plan_data
    
    def add_export_steps(self, plan_data, analysis):
        """Añade pasos para exportación de datos"""
        plan_data['Pasos']['Paso1'] = [
            {'Tipo': 'sql'},
            {'Ejecutar': 'si'},
            {'Servidor': analysis['server_info']['server']},
            {'BaseDatos': analysis['server_info']['database']},
            {'Ruta': '01_Scripts'},
            {'TipoQuery': 'simplequery'},
            {'SubtipoQuery': 'select'},
            {'Archivos': 'All'},
            {'Extension': 'csv'}
        ]
    
    def add_update_steps(self, plan_data, analysis):
        """Añade pasos para actualizaciones SQL"""
        plan_data['Pasos']['Paso1'] = [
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
        
        # Añadir paso de rollback si es complejo
        if analysis['complexity'] in ['medium', 'complex']:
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
    
    def add_procedure_steps(self, plan_data, analysis):
        """Añade pasos para stored procedures"""
        plan_data['Pasos']['Paso1'] = [
            {'Tipo': 'sql'},
            {'Ejecutar': 'si'},
            {'Servidor': analysis['server_info']['server']},
            {'BaseDatos': analysis['server_info']['database']},
            {'Ruta': '02_Sps'},
            {'TipoQuery': 'multiquery'},
            {'SubtipoQuery': 'definition'},
            {'Archivos': 'All'},
            {'Extension': 'sql'}
        ]
    
    def add_migration_steps(self, plan_data, analysis):
        """Añade pasos para migración de datos"""
        plan_data['Pasos']['PasoValidacion'] = [
            {'Tipo': 'sql'},
            {'Ejecutar': 'si'},
            {'Servidor': analysis['server_info']['server']},
            {'BaseDatos': analysis['server_info']['database']},
            {'Ruta': '00_Validacion'},
            {'TipoQuery': 'simplequery'},
            {'SubtipoQuery': 'select'},
            {'Archivos': 'All'},
            {'Extension': 'csv'}
        ]
        
        plan_data['Pasos']['PasoMigracion'] = [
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
    
    def add_python_steps(self, plan_data, analysis):
        """Añade pasos para scripts Python"""
        plan_data['Pasos']['Paso1'] = [
            {'Tipo': 'python'},
            {'Ejecutar': 'si'},
            {'Script': 'scripts/automation_script.py'},
            {'Argumentos': '--mode production'}
        ]
    
    def add_generic_steps(self, plan_data, analysis):
        """Añade pasos genéricos"""
        plan_data['Pasos']['Paso1'] = [
            {'Tipo': 'sql'},
            {'Ejecutar': 'si'},
            {'Servidor': analysis['server_info']['server']},
            {'BaseDatos': analysis['server_info']['database']},
            {'Ruta': '.'},
            {'TipoQuery': 'simplequery'},
            {'SubtipoQuery': 'auto'},
            {'Archivos': 'All'},
            {'Extension': 'csv'}
        ]
    
    def create_folder_structure(self, project_dir, analysis):
        """Crea estructura de carpetas inteligente"""
        print(f"📁 Creando estructura de carpetas...")
        
        folders = {
            'sql_export': ['01_Scripts', '02_Export', 'Result'],
            'sql_update': ['01_Scripts', '99_Revert', 'Result'],
            'stored_procedures': ['02_Sps', '99_Revert', 'Result'],
            'data_migration': ['00_Validacion', '01_Scripts', '02_Verificacion', '99_Revert', 'Result'],
            'python_script': ['scripts', 'data', 'output', 'Result'],
            'generic': ['01_Scripts', 'Result']
        }
        
        folder_list = folders.get(analysis['plan_type'], folders['generic'])
        
        for folder in folder_list:
            (project_dir / folder).mkdir(exist_ok=True)
            print(f"  ✓ {folder}/")
    
    def create_project(self, ticket_id):
        """Método principal para crear proyecto desde Jira"""
        print(f"\n🚀 JIRA AI PROJECT CREATOR")
        print(f"{'='*50}")
        
        # Obtener datos del ticket
        ticket_data = self.get_jira_ticket(ticket_id)
        if not ticket_data:
            return False
        
        # Extraer información
        project_info = self.extract_ticket_info(ticket_data)
        if not project_info:
            print(f"❌ No se pudo extraer información del ticket")
            return False
        
        # Mostrar información del ticket
        print(f"📋 Resumen: {project_info['summary']}")
        print(f"📊 Tipo: {project_info['issue_type']}")
        print(f"⚡ Prioridad: {project_info['priority']}")
        print(f"👤 Asignado: {project_info['assignee']}")
        print(f"🏷️ Estado: {project_info['status']}")
        
        # Análisis con IA
        analysis = self.ai_analyze_ticket(project_info)
        
        # Crear directorio del proyecto
        project_dir = self.workspace_dir / ticket_id
        project_dir.mkdir(parents=True, exist_ok=True)
        
        # Crear estructura de carpetas
        self.create_folder_structure(project_dir, analysis)
        
        # Generar Plan.yml inteligente
        plan_data = self.generate_smart_plan(project_info, analysis)
        plan_file = project_dir / 'Plan.yml'
        
        with open(plan_file, 'w', encoding='utf-8') as f:
            yaml.dump(plan_data, f, default_flow_style=False, allow_unicode=True, indent=2)
        
        # Crear README detallado
        self.create_smart_readme(project_dir, project_info, analysis)
        
        print(f"\n✅ Proyecto creado exitosamente:")
        print(f"   📂 Ubicación: {project_dir}")
        print(f"   📝 Plan.yml: Generado con IA")
        print(f"   📖 README.md: Documentación automática")
        print(f"   🎯 Tipo: {analysis['plan_type']}")
        print(f"   🖥️ Servidor: {analysis['server_info']['environment']}")
        
        return True
    
    def create_smart_readme(self, project_dir, project_info, analysis):
        """Crea README inteligente con análisis de IA"""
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
- **Reportado por**: {project_info['reporter']}
- **Estado**: {project_info['status']}
- **Proyecto**: {project_info['project_key']}
- **Creado**: {project_info['created'][:10] if project_info['created'] else 'N/A'}

## 📝 Descripción
{project_info['description']}

## 🏷️ Metadatos
- **Etiquetas**: {', '.join(project_info['labels']) if project_info['labels'] else 'Ninguna'}
- **Componentes**: {', '.join(project_info['components']) if project_info['components'] else 'Ninguno'}
- **Ambiente**: {project_info['environment'] if project_info['environment'] else 'No especificado'}

## 🚀 Ejecución
```bash
# Ejecutar el plan completo
python src/main.py --proyecto {project_info['ticket_id']}

# Ejecutar paso específico
python src/main.py --proyecto {project_info['ticket_id']} --paso Paso1
```

## 📁 Estructura del Proyecto
{self.get_folder_description(analysis['plan_type'])}

## ⚠️ Notas Importantes
- Plan generado automáticamente con IA el {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
- Revisar y ajustar scripts SQL según necesidades específicas
- Verificar conexiones de BD antes de ejecución
- Considerar backup antes de ejecutar en producción

---
*Generado por JIRA AI Project Creator - PlanExecutor v2.0*
"""
        
        readme_file = project_dir / 'README.md'
        with open(readme_file, 'w', encoding='utf-8') as f:
            f.write(readme_content)
    
    def get_folder_description(self, plan_type):
        """Obtiene descripción de las carpetas según el tipo de plan"""
        descriptions = {
            'sql_export': """
- `01_Scripts/`: Scripts SQL de consulta
- `02_Export/`: Archivos de exportación generados
- `Result/`: Reportes de ejecución""",
            'sql_update': """
- `01_Scripts/`: Scripts SQL de actualización
- `99_Revert/`: Scripts de rollback
- `Result/`: Reportes de ejecución""",
            'stored_procedures': """
- `02_Sps/`: Definición de stored procedures
- `99_Revert/`: Scripts para eliminar procedures
- `Result/`: Reportes de ejecución""",
            'data_migration': """
- `00_Validacion/`: Scripts de validación previa
- `01_Scripts/`: Scripts de migración principal
- `02_Verificacion/`: Scripts de verificación posterior
- `99_Revert/`: Scripts de rollback
- `Result/`: Reportes de ejecución""",
            'python_script': """
- `scripts/`: Scripts Python personalizados
- `data/`: Archivos de datos de entrada
- `output/`: Archivos de salida generados
- `Result/`: Reportes de ejecución"""
        }
        
        return descriptions.get(plan_type, """
- `01_Scripts/`: Scripts principales
- `Result/`: Reportes de ejecución""")

def main():
    parser = argparse.ArgumentParser(
        description='🤖 JIRA AI Project Creator - Genera proyectos PlanExecutor desde tickets Jira',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos de uso:
  python tools/CreateProjectFromJira.py VB-12345 \\
    --jira-url https://company.atlassian.net \\
    --username user@company.com \\
    --token your_api_token

  python tools/CreateProjectFromJira.py CHG0134567 \\
    --jira-url https://company.atlassian.net \\
    --username user@company.com \\
    --token your_api_token
        """
    )
    
    parser.add_argument('ticket_id', help='ID del ticket Jira (ej: VB-12345, CHG0134567)')
    parser.add_argument('--jira-url', required=True, help='URL base de Jira')
    parser.add_argument('--username', required=True, help='Usuario de Jira')
    parser.add_argument('--token', required=True, help='API Token de Jira')
    
    args = parser.parse_args()
    
    try:
        # Crear generador con IA
        creator = JiraAIProjectCreator(args.jira_url, args.username, args.token)
        
        # Crear proyecto inteligente
        success = creator.create_project(args.ticket_id)
        
        if success:
            print(f"\n🎉 ¡PROYECTO CREADO CON ÉXITO!")
            print(f"   Ejecuta: python src/main.py --proyecto {args.ticket_id}")
            sys.exit(0)
        else:
            print(f"\n❌ Error al crear el proyecto")
            sys.exit(1)
            
    except KeyboardInterrupt:
        print(f"\n⏹️ Operación cancelada por el usuario")
        sys.exit(1)
    except Exception as e:
        print(f"\n💥 Error inesperado: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()