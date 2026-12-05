#!/bin/bash

# 🤖 JIRA AI PROJECT CREATOR - Interfaz Interactiva
# Script para crear proyectos PlanExecutor desde Jira con IA
# PlanExecutor v2.0 - Feature Branch

set -e

# Colores para la interfaz
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
PURPLE='\033[0;35m'
ORANGE='\033[0;33m'
NC='\033[0m' # No Color

# Configuración
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" &> /dev/null && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
CONFIG_FILE="$PROJECT_ROOT/.jira_config"
PYTHON_CREATOR="$SCRIPT_DIR/CreateProjectFromJira.py"

# Banner animado
show_banner() {
    clear
    echo -e "${BLUE}╔══════════════════════════════════════════════════════════════╗${NC}"
    echo -e "${BLUE}║${NC}                                                              ${BLUE}║${NC}"
    echo -e "${BLUE}║${NC}        ${PURPLE}🤖 JIRA AI PROJECT CREATOR${NC} ${YELLOW}v2.0${NC}              ${BLUE}║${NC}"
    echo -e "${BLUE}║${NC}           ${CYAN}Creación Inteligente de Proyectos${NC}             ${BLUE}║${NC}"
    echo -e "${BLUE}║${NC}                                                              ${BLUE}║${NC}"
    echo -e "${BLUE}║${NC}  ${GREEN}✨ Análisis automático con IA${NC}                        ${BLUE}║${NC}"
    echo -e "${BLUE}║${NC}  ${GREEN}🎯 Detección inteligente de tipo de plan${NC}             ${BLUE}║${NC}"
    echo -e "${BLUE}║${NC}  ${GREEN}🖥️ Sugerencia automática de servidores${NC}               ${BLUE}║${NC}"
    echo -e "${BLUE}║${NC}  ${GREEN}📁 Estructura de carpetas optimizada${NC}                 ${BLUE}║${NC}"
    echo -e "${BLUE}║${NC}                                                              ${BLUE}║${NC}"
    echo -e "${BLUE}╚══════════════════════════════════════════════════════════════╝${NC}"
    echo ""
}

# Verificar dependencias
check_dependencies() {
    echo -e "${CYAN}🔍 Verificando dependencias...${NC}"
    
    # Python
    if ! command -v python3 &> /dev/null; then
        echo -e "${RED}❌ Error: Python 3 no está instalado${NC}"
        echo -e "${YELLOW}   Instala Python 3 para continuar${NC}"
        exit 1
    fi
    
    # Script principal
    if [ ! -f "$PYTHON_CREATOR" ]; then
        echo -e "${RED}❌ Error: No se encuentra CreateProjectFromJira.py${NC}"
        exit 1
    fi
    
    # Paquetes Python
    if ! python3 -c "import requests, yaml" 2>/dev/null; then
        echo -e "${YELLOW}⚡ Instalando dependencias Python...${NC}"
        python3 -m pip install requests PyYAML > /dev/null 2>&1 || {
            echo -e "${RED}❌ Error instalando dependencias Python${NC}"
            echo -e "${YELLOW}   Ejecuta: pip install requests PyYAML${NC}"
            exit 1
        }
    fi
    
    echo -e "${GREEN}✅ Dependencias verificadas${NC}"
    sleep 1
}

# Cargar configuración existente
load_config() {
    if [ -f "$CONFIG_FILE" ]; then
        source "$CONFIG_FILE"
        echo -e "${GREEN}📁 Configuración cargada${NC}"
        return 0
    else
        return 1
    fi
}

# Configuración inicial interactiva
setup_config() {
    echo -e "${CYAN}⚙️ CONFIGURACIÓN DE CREDENCIALES JIRA${NC}"
    echo -e "${YELLOW}═══════════════════════════════════════${NC}"
    echo ""
    
    # URL de Jira
    echo -e "${BLUE}🌐 URL de Jira:${NC}"
    echo -e "${YELLOW}   Ejemplo: https://tucompany.atlassian.net${NC}"
    echo -n -e "${CYAN}   URL: ${NC}"
    read JIRA_URL
    
    # Validar URL
    if [[ ! "$JIRA_URL" =~ ^https?:// ]]; then
        echo -e "${RED}❌ URL inválida. Debe comenzar con http:// o https://${NC}"
        return 1
    fi
    
    echo ""
    
    # Usuario
    echo -e "${BLUE}👤 Usuario de Jira:${NC}"
    echo -e "${YELLOW}   Tu email de Jira${NC}"
    echo -n -e "${CYAN}   Usuario: ${NC}"
    read JIRA_USERNAME
    
    echo ""
    
    # Token API
    echo -e "${BLUE}🔑 API Token de Jira:${NC}"
    echo -e "${YELLOW}   Genera tu token en: ${CYAN}https://id.atlassian.com/manage/api-tokens${NC}"
    echo -e "${YELLOW}   El token no se mostrará mientras lo escribes${NC}"
    echo -n -e "${CYAN}   Token: ${NC}"
    read -s JIRA_TOKEN
    echo ""
    
    # Validar que no esté vacío
    if [ -z "$JIRA_URL" ] || [ -z "$JIRA_USERNAME" ] || [ -z "$JIRA_TOKEN" ]; then
        echo -e "${RED}❌ Todos los campos son obligatorios${NC}"
        return 1
    fi
    
    # Guardar configuración
    cat > "$CONFIG_FILE" << EOF
# Configuración de Jira para PlanExecutor
# Generado el $(date)
JIRA_URL="$JIRA_URL"
JIRA_USERNAME="$JIRA_USERNAME"
JIRA_TOKEN="$JIRA_TOKEN"
EOF
    
    chmod 600 "$CONFIG_FILE"
    echo ""
    echo -e "${GREEN}✅ Configuración guardada correctamente${NC}"
    echo -e "${CYAN}📁 Archivo: $CONFIG_FILE${NC}"
    
    return 0
}

# Mostrar menú principal
show_menu() {
    echo -e "${YELLOW}┌─ OPCIONES DISPONIBLES ────────────────────────────────────────┐${NC}"
    echo -e "${YELLOW}│${NC}                                                               ${YELLOW}│${NC}"
    echo -e "${YELLOW}│${NC}  ${CYAN}1.${NC} 🎯 Crear proyecto desde ticket específico            ${YELLOW}│${NC}"
    echo -e "${YELLOW}│${NC}  ${CYAN}2.${NC} 📋 Crear múltiples proyectos (lote)                 ${YELLOW}│${NC}"
    echo -e "${YELLOW}│${NC}  ${CYAN}3.${NC} ⚙️ Reconfigurar credenciales Jira                   ${YELLOW}│${NC}"
    echo -e "${YELLOW}│${NC}  ${CYAN}4.${NC} 🔍 Probar conexión con Jira                         ${YELLOW}│${NC}"
    echo -e "${YELLOW}│${NC}  ${CYAN}5.${NC} 📖 Ver ayuda y ejemplos                             ${YELLOW}│${NC}"
    echo -e "${YELLOW}│${NC}  ${CYAN}6.${NC} 🚪 Salir                                            ${YELLOW}│${NC}"
    echo -e "${YELLOW}│${NC}                                                               ${YELLOW}│${NC}"
    echo -e "${YELLOW}└───────────────────────────────────────────────────────────────┘${NC}"
    echo ""
    echo -n -e "${BLUE}Selecciona una opción (1-6): ${NC}"
}

# Crear proyecto desde ticket único
create_single_project() {
    echo ""
    echo -e "${CYAN}🎯 CREACIÓN DE PROYECTO ÚNICO${NC}"
    echo -e "${BLUE}════════════════════════════════${NC}"
    echo ""
    
    echo -e "${YELLOW}Tipos de tickets soportados:${NC}"
    echo -e "${GREEN}• VB-12345${NC} (Ejemplo)"
    echo -e "${GREEN}• CHG0134567${NC} (Change Request)"
    echo -e "${GREEN}• INC0877788${NC} (Incident)" 
    echo -e "${GREEN}• RITM0904590${NC} (Request Item)"
    echo ""
    
    echo -n -e "${BLUE}🎫 ID del ticket: ${NC}"
    read ticket_id
    
    if [ -z "$ticket_id" ]; then
        echo -e "${RED}❌ ID de ticket requerido${NC}"
        return 1
    fi
    
    # Validar formato básico
    if ! [[ "$ticket_id" =~ ^[A-Z]+-[0-9]+$|^[A-Z]{3}[0-9]+$ ]]; then
        echo -e "${ORANGE}⚠️ Formato de ticket inusual: $ticket_id${NC}"
        echo -n -e "${BLUE}¿Continuar de todos modos? (s/n): ${NC}"
        read continue_anyway
        if [ "$continue_anyway" != "s" ] && [ "$continue_anyway" != "S" ]; then
            return 1
        fi
    fi
    
    echo ""
    echo -e "${YELLOW}🚀 Iniciando creación con IA...${NC}"
    echo ""
    
    # Ejecutar creador Python
    if python3 "$PYTHON_CREATOR" "$ticket_id" \
        --jira-url "$JIRA_URL" \
        --username "$JIRA_USERNAME" \
        --token "$JIRA_TOKEN"; then
        
        echo ""
        echo -e "${GREEN}════════════════════════════════════════════════════════════════${NC}"
        echo -e "${GREEN}🎉 ¡PROYECTO CREADO EXITOSAMENTE!${NC}"
        echo -e "${GREEN}════════════════════════════════════════════════════════════════${NC}"
        echo ""
        
        # Opciones post-creación
        echo -e "${YELLOW}¿Qué deseas hacer ahora?${NC}"
        echo -e "${CYAN}1.${NC} 🚀 Ejecutar el plan inmediatamente"
        echo -e "${CYAN}2.${NC} 📁 Abrir carpeta del proyecto"
        echo -e "${CYAN}3.${NC} 📝 Ver el Plan.yml generado"
        echo -e "${CYAN}4.${NC} 🏠 Volver al menú principal"
        echo ""
        echo -n -e "${BLUE}Opción: ${NC}"
        read post_action
        
        case $post_action in
            1)
                echo -e "${CYAN}🔄 Ejecutando plan...${NC}"
                python src/main.py --proyecto "$ticket_id"
                ;;
            2)
                echo -e "${CYAN}📁 Abriendo: workspace/$ticket_id${NC}"
                if command -v open &> /dev/null; then
                    open "workspace/$ticket_id"
                elif command -v xdg-open &> /dev/null; then
                    xdg-open "workspace/$ticket_id"
                else
                    echo -e "${YELLOW}   Ubicación: $(pwd)/workspace/$ticket_id${NC}"
                fi
                ;;
            3)
                echo -e "${CYAN}📝 Mostrando Plan.yml:${NC}"
                echo ""
                if [ -f "workspace/$ticket_id/Plan.yml" ]; then
                    cat "workspace/$ticket_id/Plan.yml"
                else
                    echo -e "${RED}❌ Plan.yml no encontrado${NC}"
                fi
                ;;
            *)
                echo -e "${GREEN}👍 Volviendo al menú principal...${NC}"
                ;;
        esac
        
    else
        echo ""
        echo -e "${RED}❌ Error al crear el proyecto${NC}"
        echo -e "${YELLOW}💡 Verifica las credenciales y conexión a Jira${NC}"
        return 1
    fi
}

# Crear múltiples proyectos
create_batch_projects() {
    echo ""
    echo -e "${CYAN}📋 CREACIÓN DE PROYECTOS EN LOTE${NC}"
    echo -e "${BLUE}═══════════════════════════════════${NC}"
    echo ""
    
    echo -e "${YELLOW}Ingresa los IDs de tickets separados por espacios:${NC}"
    echo -e "${YELLOW}Ejemplo: VB-12345 CHG0134567 INC0877788${NC}"
    echo ""
    echo -n -e "${BLUE}🎫 Tickets: ${NC}"
    read tickets_input
    
    if [ -z "$tickets_input" ]; then
        echo -e "${RED}❌ Lista de tickets requerida${NC}"
        return 1
    fi
    
    # Convertir en array
    read -a tickets_array <<< "$tickets_input"
    total_tickets=${#tickets_array[@]}
    
    echo ""
    echo -e "${YELLOW}📊 Se procesarán $total_tickets tickets${NC}"
    echo -n -e "${BLUE}¿Continuar? (s/n): ${NC}"
    read confirm
    
    if [ "$confirm" != "s" ] && [ "$confirm" != "S" ]; then
        return 1
    fi
    
    echo ""
    echo -e "${CYAN}🚀 Iniciando procesamiento en lote...${NC}"
    echo ""
    
    success_count=0
    error_count=0
    
    for i in "${!tickets_array[@]}"; do
        ticket_id="${tickets_array[$i]}"
        current=$((i + 1))
        
        echo -e "${YELLOW}[$current/$total_tickets] Procesando: $ticket_id${NC}"
        
        if python3 "$PYTHON_CREATOR" "$ticket_id" \
            --jira-url "$JIRA_URL" \
            --username "$JIRA_USERNAME" \
            --token "$JIRA_TOKEN"; then
            ((success_count++))
            echo -e "${GREEN}  ✅ $ticket_id - Creado exitosamente${NC}"
        else
            ((error_count++))
            echo -e "${RED}  ❌ $ticket_id - Error en creación${NC}"
        fi
        echo ""
    done
    
    # Resumen final
    echo -e "${BLUE}════════════════════════════════════════════════════════════════${NC}"
    echo -e "${GREEN}📊 RESUMEN DE PROCESAMIENTO EN LOTE${NC}"
    echo -e "${BLUE}════════════════════════════════════════════════════════════════${NC}"
    echo -e "${GREEN}✅ Exitosos: $success_count${NC}"
    echo -e "${RED}❌ Errores: $error_count${NC}"
    echo -e "${CYAN}📁 Total: $total_tickets${NC}"
    echo ""
}

# Probar conexión
test_connection() {
    echo ""
    echo -e "${CYAN}🔍 PROBANDO CONEXIÓN CON JIRA${NC}"
    echo -e "${BLUE}═══════════════════════════════════${NC}"
    echo ""
    
    echo -e "${YELLOW}Servidor: $JIRA_URL${NC}"
    echo -e "${YELLOW}Usuario: $JIRA_USERNAME${NC}"
    echo ""
    
    # Test básico con API
    echo -e "${CYAN}Probando autenticación...${NC}"
    
    if curl -s --fail -u "$JIRA_USERNAME:$JIRA_TOKEN" \
        "$JIRA_URL/rest/api/3/myself" > /dev/null; then
        echo -e "${GREEN}✅ Conexión exitosa${NC}"
        echo -e "${GREEN}✅ Credenciales válidas${NC}"
        echo -e "${GREEN}✅ Acceso a API confirmado${NC}"
    else
        echo -e "${RED}❌ Error de conexión${NC}"
        echo -e "${YELLOW}💡 Verifica:${NC}"
        echo -e "${YELLOW}   • URL de Jira correcta${NC}"
        echo -e "${YELLOW}   • Credenciales válidas${NC}"
        echo -e "${YELLOW}   • Conexión a Internet${NC}"
    fi
    
    echo ""
}

# Mostrar ayuda
show_help() {
    echo ""
    echo -e "${CYAN}📖 AYUDA Y EJEMPLOS${NC}"
    echo -e "${BLUE}═══════════════════════${NC}"
    echo ""
    
    echo -e "${YELLOW}🎯 Tipos de tickets soportados:${NC}"
    echo -e "${GREEN}• VB-12345${NC}     - Tickets Ejemplo"
    echo -e "${GREEN}• CHG0134567${NC}   - Change Requests"
    echo -e "${GREEN}• INC0877788${NC}   - Incidents"
    echo -e "${GREEN}• RITM0904590${NC}  - Request Items"
    echo ""
    
    echo -e "${YELLOW}🤖 Funcionalidades de IA:${NC}"
    echo -e "${GREEN}• Análisis automático del contenido del ticket${NC}"
    echo -e "${GREEN}• Detección inteligente del tipo de trabajo${NC}"
    echo -e "${GREEN}• Sugerencia automatica de servidor y ambiente${NC}"
    echo -e "${GREEN}• Generación de Plan.yml optimizado${NC}"
    echo -e "${GREEN}• Creación de estructura de carpetas personalizada${NC}"
    echo ""
    
    echo -e "${YELLOW}🔧 Tipos de planes detectados automáticamente:${NC}"
    echo -e "${CYAN}• sql_export${NC}      - Consultas y exportación de datos"
    echo -e "${CYAN}• sql_update${NC}      - Actualizaciones y modificaciones"
    echo -e "${CYAN}• stored_procedures${NC} - Creación de procedimientos"
    echo -e "${CYAN}• data_migration${NC}   - Migración de datos"
    echo -e "${CYAN}• python_script${NC}    - Automatización con Python"
    echo -e "${CYAN}• maintenance${NC}      - Tareas de mantenimiento"
    echo ""
    
    echo -e "${YELLOW}⚙️ Configuración de API Token:${NC}"
    echo -e "${CYAN}1. Ve a: https://id.atlassian.com/manage/api-tokens${NC}"
    echo -e "${CYAN}2. Crea un nuevo token${NC}"
    echo -e "${CYAN}3. Copia el token generado${NC}"
    echo -e "${CYAN}4. Úsalo en la configuración${NC}"
    echo ""
    
    echo -e "${YELLOW}🚀 Flujo de trabajo típico:${NC}"
    echo -e "${CYAN}1. Configurar credenciales (primera vez)${NC}"
    echo -e "${CYAN}2. Crear proyecto desde ticket${NC}"
    echo -e "${CYAN}3. Revisar Plan.yml generado${NC}"
    echo -e "${CYAN}4. Ejecutar: python src/main.py --proyecto TICKET_ID${NC}"
    echo ""
}

# Función principal
main() {
    # Verificar dependencias
    check_dependencies
    
    # Mostrar banner
    show_banner
    
    # Cargar configuración
    if ! load_config; then
        echo -e "${YELLOW}🔧 Primera vez: configurando credenciales...${NC}"
        echo ""
        if ! setup_config; then
            echo -e "${RED}❌ Error en la configuración${NC}"
            exit 1
        fi
        echo ""
        echo -e "${GREEN}🎉 ¡Configuración completada!${NC}"
        sleep 2
    fi
    
    # Bucle principal del menú
    while true; do
        echo ""
        show_menu
        read choice
        
        case $choice in
            1)
                create_single_project
                echo ""
                echo -n -e "${BLUE}Presiona Enter para continuar...${NC}"
                read
                ;;
            2)
                create_batch_projects
                echo ""
                echo -n -e "${BLUE}Presiona Enter para continuar...${NC}"
                read
                ;;
            3)
                echo ""
                if setup_config; then
                    echo -e "${GREEN}✅ Credenciales actualizadas${NC}"
                else
                    echo -e "${RED}❌ Error actualizando credenciales${NC}"
                fi
                echo ""
                echo -n -e "${BLUE}Presiona Enter para continuar...${NC}"
                read
                ;;
            4)
                test_connection
                echo ""
                echo -n -e "${BLUE}Presiona Enter para continuar...${NC}"
                read
                ;;
            5)
                show_help
                echo ""
                echo -n -e "${BLUE}Presiona Enter para continuar...${NC}"
                read
                ;;
            6)
                echo ""
                echo -e "${GREEN}🎉 ¡Gracias por usar JIRA AI Project Creator!${NC}"
                echo -e "${CYAN}👋 ¡Hasta la próxima!${NC}"
                echo ""
                exit 0
                ;;
            *)
                echo ""
                echo -e "${RED}❌ Opción inválida. Selecciona 1-6.${NC}"
                sleep 1
                ;;
        esac
    done
}

# Ejecutar solo si se llama directamente
if [ "${BASH_SOURCE[0]}" == "${0}" ]; then
    main "$@"
fi