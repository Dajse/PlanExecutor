# 🤖 JIRA AI Project Creator - Feature Branch

**Nueva Funcionalidad: Creación Inteligente de Proyectos desde Jira con IA**

## 🎯 Descripción

Esta feature añade capacidades de inteligencia artificial para crear proyectos PlanExecutor automáticamente desde tickets de Jira, analizando el contenido y generando planes optimizados.

## ✨ Funcionalidades Nuevas

### 🧠 Análisis Automático con IA
- **Detección inteligente del tipo de plan** basado en contenido del ticket
- **Sugerencia automática de servidores** y ambientes
- **Análisis de complejidad** del trabajo requerido
- **Generación de estructura de carpetas** personalizada

### 🎯 Tipos de Planes Detectados Automáticamente
- `sql_export` - Consultas y exportación de datos
- `sql_update` - Actualizaciones y modificaciones
- `stored_procedures` - Creación de procedimientos almacenados
- `data_migration` - Migración de datos
- `maintenance` - Tareas de mantenimiento
- `python_automation` - Automatización con scripts Python
- `create_tables` - Creación de tablas y estructuras

### 🔧 Mapeo Inteligente de Servidores
El sistema detecta automáticamente el ambiente objetivo:
- **Desarrollo**: `ejemplosql-desa01.database.windows.net`
- **Certificación**: `ejemplosql-cert01.database.windows.net`
- **Producción**: `ejemplosql-prod01.database.windows.net`
- **PPPP**: `ejemplosql2-cert01.database.windows.net`

## 📂 Archivos Añadidos

### 1. `tools/CreateProjectFromJira.py`
**Script principal con IA** para creación de proyectos
- Conexión a Jira API
- Análisis inteligente de tickets
- Generación automática de Plan.yml
- Creación de estructura de carpetas optimizada

### 2. `Scripts/JiraProjectCreator.sh` 
**Interfaz interactiva** para facilitar el uso
- Menú intuitivo con colores
- Configuración automática de credenciales
- Creación individual o en lote
- Prueba de conexión

### 3. `tools/jira_ai_templates.json`
**Configuración de IA** con templates y reglas
- Patrones de detección por keywords
- Mapeo de servidores
- Estructuras de carpetas por tipo
- Análisis de complejidad

### 4. `tools/JIRA_INTEGRATION_README.md`
**Documentación completa** de la funcionalidad

## 🚀 Uso Rápido

### Opción 1: Interfaz Interactiva (Recomendado)
```bash
Scripts/JiraProjectCreator.sh
```

### Opción 2: Línea de Comandos
```bash
python3 tools/CreateProjectFromJira.py VB-12345 \
  --jira-url https://tucompany.atlassian.net \
  --username tu.email@company.com \
  --token tu_api_token
```

## ⚙️ Configuración Inicial

### 1. Obtener API Token de Jira
1. Ve a: https://id.atlassian.com/manage/api-tokens
2. Crea un nuevo token
3. Copia el token generado

### 2. Primera Configuración
Al ejecutar por primera vez `JiraProjectCreator.sh`, el sistema pedirá:
- URL de Jira
- Usuario (email)
- API Token

Las credenciales se guardan de forma segura en `.jira_config`

## 🔍 Ejemplos de Análisis Automático

### Ticket de Exportación
**Entrada:**
```
Título: "Exportar datos de ventas a CSV"
Descripción: "Necesito consultar las ventas del mes y exportar a CSV"
```

**IA Detecta:**
- Tipo: `sql_export`
- Servidor: Desarrollo (por defecto)
- Estructura: `01_Scripts/`, `02_Export/`, `Result/`

### Ticket de Actualización
**Entrada:**
```
Título: "Actualizar tabla de productos en producción"
Descripción: "Modificar precios en tabla productos ambiente productivo"
```

**IA Detecta:**
- Tipo: `sql_update`
- Servidor: Producción
- Estructura: `01_Scripts/`, `99_Revert/`, `Result/`

### Ticket de Procedimiento
**Entrada:**
```
Título: "Crear SP para calcular comisiones"
Descripción: "Desarrollar stored procedure sp_CalcularComisiones"
```

**IA Detecta:**
- Tipo: `stored_procedures`
- Servidor: Desarrollo
- Estructura: `02_Sps/`, `99_Revert/`, `Result/`

## 🎛️ Plan.yml Generado Automáticamente

Ejemplo de plan generado para exportación:
```yaml
TK: VB-12345
Pasos:
  Paso1:
    - Tipo: sql
    - Ejecutar: si
    - Servidor: ejemplosql-desa01.database.windows.net
    - BaseDatos: ejemplodb-desa01
    - Ruta: 01_Scripts
    - TipoQuery: simplequery
    - SubtipoQuery: select
    - Archivos: All
    - Extension: csv
  Paso2:
    - Tipo: python
    - Ejecutar: si
    - Script: src/GenertateCSVv1_PRD.py
    - Argumentos: --format csv --export
```

## 🛡️ Seguridad

- **Credenciales**: Se almacenan localmente en `.jira_config` con permisos 600
- **API Token**: Solo se requiere para la API de Jira, no passwords
- **Validación**: Verificación de formatos de ticket antes de procesamiento

## 🔧 Dependencias

```bash
# Python packages necesarios
pip install requests PyYAML

# Para verificar conexión (opcional)
curl
```

## 🧪 Testing

### Probar Conexión
```bash
Scripts/JiraProjectCreator.sh
# Seleccionar opción 4: "Probar conexión con Jira"
```

### Crear Proyecto de Prueba
```bash
python3 tools/CreateProjectFromJira.py TICKET-ID \
  --jira-url https://tucompany.atlassian.net \
  --username tu.email@company.com \
  --token tu_api_token
```

## 📊 Tipos de Tickets Soportados

- **VB-12345** - Tickets Ejemplo
- **CHG0134567** - Change Requests
- **INC0877788** - Incidents  
- **RITM0904590** - Request Items
- **Formato personalizado** - Con validación flexible

## 🔄 Flujo de Trabajo Completo

1. **Identificar ticket** en Jira
2. **Ejecutar creador**: `Scripts/JiraProjectCreator.sh`
3. **IA analiza** contenido y genera plan optimizado
4. **Revisar** Plan.yml y estructura generada
5. **Ejecutar plan**: `python src/main.py --proyecto TICKET_ID`
6. **Verificar resultados** en carpeta `Result/`

## 🤝 Integración con PlanExecutor Existente

Esta funcionalidad se integra perfectamente con el sistema existente:
- **Compatible** con todos los formatos de Plan.yml actuales
- **Extiende** las capacidades sin romper funcionalidad existente
- **Mantiene** la estructura de carpetas y archivos actual
- **Genera** proyectos que se ejecutan con `main.py` normalmente

## 🚧 Limitaciones Actuales

- Requiere conexión a Internet para acceder a Jira
- API Token debe tener permisos de lectura en Jira
- Análisis de IA basado en patrones de texto (no ML avanzado)
- Solo soporta creación de planes, no ejecución automática

## 🔄 Próximas Mejoras

- [ ] **Análisis ML** más avanzado del contenido
- [ ] **Integración con GitHub** para automatización completa
- [ ] **Templates personalizables** por usuario/proyecto
- [ ] **Cache de tickets** para trabajo offline
- [ ] **Análisis de dependencias** entre tickets
- [ ] **Sugerencias de scripts SQL** basadas en descripción

## 🐛 Troubleshooting

### Error de Conexión
```bash
# Verificar credenciales
Scripts/JiraProjectCreator.sh
# Opción 4: Probar conexión
```

### Ticket no Encontrado
- Verificar que el ID del ticket sea correcto
- Confirmar permisos de acceso al ticket en Jira

### Error de Python
```bash
# Instalar dependencias
pip install requests PyYAML
```

---

## 📞 Soporte

Esta funcionalidad está en **feature branch** `feature/jira-integration`.
Para reportar issues o sugerir mejoras, crear ticket en el repositorio.

**Desarrollado por**: Sistema PlanExecutor v2.0  
**Fecha**: 27 de Febrero 2026  
**Branch**: feature/jira-integration