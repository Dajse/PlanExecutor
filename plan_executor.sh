#!/usr/bin/env bash

# Si se invoca con sh/dash o bash en modo POSIX (sin sustitución de procesos),
# re-ejecutar con bash completo
if [ -z "${BASH_VERSION:-}" ] || set -o 2>/dev/null | grep -q "^posix[[:space:]]*on"; then
    exec bash "$0" "$@"
fi

# Script para mostrar menú de proyectos en workspace y ejecutar main.py
# Autor: Generado automáticamente
# Fecha: $(date)

set -e

# Colores para el output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
PURPLE='\033[0;35m'
NC='\033[0m' # No Color

# Forma de conexión / autenticación Azure (la lee get_database_token() en Python):
#   auto    — CLI → navegador (MFA) → device code (defecto)
#   cli     — solo Azure CLI (`az login`)
#   browser — solo navegador (MFA)
#   device  — solo device code (MFA, sin navegador local)
current_auth_mode() {
    local mode
    mode=$(echo "${PLANEXECUTOR_AUTH:-auto}" | tr '[:upper:]' '[:lower:]')
    case "$mode" in
        auto|cli|browser|device) echo "$mode" ;;
        *) echo "auto" ;;
    esac
}

auth_mode_label() {
    case "$(current_auth_mode)" in
        cli) echo "cli (Azure CLI)" ;;
        browser) echo "browser (MFA)" ;;
        device) echo "device (MFA)" ;;
        *) echo "auto (CLI → navegador → device)" ;;
    esac
}

# Archivo local (no versionado, patrón .env.*) que recuerda el último login,
# como hace SSMS con la última conexión. Solo guarda modo y tenant, nunca tokens.
AUTH_CONFIG_FILE=".env.auth"

load_auth_config() {
    # Blindado para 'set -e': los grep sin coincidencia devuelven 1 y
    # antes mataban el script en silencio a medio arrancar.
    [ -f "$AUTH_CONFIG_FILE" ] || return 0
    if [ -z "${PLANEXECUTOR_AUTH:-}" ]; then
        local saved
        saved=$(grep -E '^PLANEXECUTOR_AUTH=(auto|cli|browser|device)$' "$AUTH_CONFIG_FILE" 2>/dev/null | tail -1 | cut -d= -f2 || true)
        [ -n "$saved" ] && export PLANEXECUTOR_AUTH="$saved"
    fi
    if [ -z "${PLANEXECUTOR_TENANT_ID:-}" ]; then
        local saved_tenant
        saved_tenant=$(grep -E '^PLANEXECUTOR_TENANT_ID=[A-Za-z0-9.-]+$' "$AUTH_CONFIG_FILE" 2>/dev/null | tail -1 | cut -d= -f2 || true)
        [ -n "$saved_tenant" ] && export PLANEXECUTOR_TENANT_ID="$saved_tenant"
    fi
    return 0
}

save_auth_config() {
    {
        echo "PLANEXECUTOR_AUTH=$(current_auth_mode)"
        if [ -n "${PLANEXECUTOR_TENANT_ID:-}" ]; then
            echo "PLANEXECUTOR_TENANT_ID=$PLANEXECUTOR_TENANT_ID"
        fi
    } > "$AUTH_CONFIG_FILE"
}

current_tenant_label() {
    if [ -n "${PLANEXECUTOR_TENANT_ID:-}" ]; then
        echo "${PLANEXECUTOR_TENANT_ID:0:8}…"
    else
        echo "no fijado"
    fi
}

# Pide el token ahora mismo (dispara el MFA en navegador o device code) y
# muestra con qué cuenta quedó la sesión, como el diálogo de SSMS.
# El python hereda la terminal (sin captura) para que el código de device
# y la URL se vean EN VIVO mientras espera; el resultado viaja por archivo.
do_login_now() {
    echo -e "${CYAN}🔑 Iniciando sesión ($(auth_mode_label), tenant $(current_tenant_label))...${NC}"
    local result_file
    result_file="$(mktemp)"
    export PLANEXECUTOR_LOGIN_RESULT="$result_file"
    python -u <<'PYEOF'
import base64, json, os, sys
sys.path.insert(0, 'src')
import GenertateCSVv1_PRD as g
try:
    token = g.get_database_token()
except Exception as e:
    print(f"LOGIN_ERROR {e}")
    raise SystemExit(1)
payload = token[0].split('.')[1]
payload += '=' * (-len(payload) % 4)
claims = json.loads(base64.urlsafe_b64decode(payload))
user = claims.get('upn') or claims.get('preferred_username') or claims.get('unique_name') or '?'
with open(os.environ['PLANEXECUTOR_LOGIN_RESULT'], 'w') as f:
    f.write(f"LOGIN_OK user={user} len={len(token[0])}\n")
PYEOF
    local rc=$?
    unset PLANEXECUTOR_LOGIN_RESULT
    if [ $rc -eq 0 ] && grep -q '^LOGIN_OK' "$result_file" 2>/dev/null; then
        local user
        user=$(grep '^LOGIN_OK' "$result_file" | sed 's/.*user=//; s/ len=.*//')
        echo -e "${GREEN}✅ Sesión iniciada como: $user${NC}"
    else
        show_error "No se pudo iniciar sesión (¿cerraste el navegador o venció el código?)."
    fi
    rm -f "$result_file"
    echo ""
    read -p "Presione Enter para continuar..."
}

# Punto 4 del menú Conexión: pide servidor y BD e intenta conectarse con el
# mismo token/driver que las ejecuciones (SELECT @@VERSION + SELECT 'ok').
test_connection_now() {
    echo ""
    read -p "Servidor (nombre corto o FQDN): " tc_server
    read -p "Base de datos: " tc_db
    tc_server=$(echo "$tc_server" | tr -d '[:space:]')
    tc_db=$(echo "$tc_db" | tr -d '[:space:]')
    if [ -z "$tc_server" ] || [ -z "$tc_db" ]; then
        show_error "Servidor y base de datos son obligatorios."
        echo ""
        read -p "Presione Enter para continuar..."
        return 1
    fi
    if [[ "$tc_server" != *.* ]]; then
        tc_server="$tc_server.database.windows.net"
    fi
    echo ""
    echo -e "${CYAN}Probando conexión a $tc_server / $tc_db ...${NC}"
    echo -e "${YELLOW}(puede abrir el navegador si el modo requiere MFA)${NC}"
    # Se muestra el progreso en vivo (tee) y se guarda copia para el detalle.
    tc_tmp=$(mktemp "${TMPDIR:-/tmp}/planexec-testconn.XXXXXX")
    PLANEXECUTOR_TEST_SERVER="$tc_server" PLANEXECUTOR_TEST_DB="$tc_db" python - <<'PYEOF' 2>&1 | tee "$tc_tmp"
import os
import sys
import traceback
sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), 'src'))
from GenertateCSVv1_PRD import test_connection
try:
    res = test_connection(os.environ['PLANEXECUTOR_TEST_SERVER'],
                          os.environ['PLANEXECUTOR_TEST_DB'])
    print("TEST_OK prueba=%s" % res['prueba'])
    print("TEST_VERSION %s" % str(res['version']).splitlines()[0])
except Exception:
    traceback.print_exc()
    raise SystemExit(1)
PYEOF
    local rc=${PIPESTATUS[0]}
    tc_out=$(cat "$tc_tmp")
    rm -f "$tc_tmp"
    if [ $rc -eq 0 ]; then
        echo ""
        echo -e "${GREEN}✅ Conexión exitosa a $tc_server / $tc_db${NC}"
        echo "$tc_out" | grep '^TEST_VERSION' | sed 's/^TEST_VERSION //'
    else
        echo ""
        show_error "✗ Falló la conexión a $tc_server / $tc_db"
        echo -e "${YELLOW}Detalle:${NC}"
        echo "$tc_out"
    fi
    echo ""
    read -p "Presione Enter para continuar..."
    return $rc
}

# Submenú Conexión / Login estilo SSMS: modo, tenant e inicio de sesión.
# Exporta PLANEXECUTOR_AUTH / PLANEXECUTOR_TENANT_ID para que los herede python.
select_auth_mode() {
    while true; do
        echo ""
        echo -e "${PURPLE}╔══════════════════════════════════════════════════╗${NC}"
        echo -e "${PURPLE}║${NC}            ${CYAN}🔑 CONEXIÓN / LOGIN${NC}                    ${PURPLE}║${NC}"
        echo -e "${PURPLE}╠══════════════════════════════════════════════════╣${NC}"
        echo -e "${PURPLE}║${NC} Modo: $(auth_mode_label)${PURPLE}║${NC}"
        echo -e "${PURPLE}║${NC} Tenant: $(current_tenant_label)${PURPLE}║${NC}"
        echo -e "${PURPLE}╚══════════════════════════════════════════════════╝${NC}"
        echo ""
        echo -e "${GREEN}1) Modo de autenticación${NC}"
        echo -e "${GREEN}2) Tenant (Directorio)${NC}"
        echo -e "${GREEN}3) Iniciar sesión ahora${NC}"
        echo -e "${GREEN}4) Probar conexión${NC}"
        echo -e "${CYAN}0) Volver${NC}"
        echo ""
        read -p "$(echo -e ${CYAN}Seleccione una opción [0-4]: ${NC})" auth_opt
        case "$auth_opt" in
            1)
                echo ""
                echo -e "${GREEN}1) auto${NC} — CLI → navegador → device code (defecto)"
                echo -e "${GREEN}2) cli${NC} — solo Azure CLI (\`az login\`)"
                echo -e "${GREEN}3) browser${NC} — solo navegador (MFA)"
                echo -e "${GREEN}4) device${NC} — solo device code microsoft.com/devicelogin (MFA)"
                read -p "$(echo -e ${CYAN}Modo [1-4]: ${NC})" auth_choice
                case "$auth_choice" in
                    1) export PLANEXECUTOR_AUTH="auto" ;;
                    2) export PLANEXECUTOR_AUTH="cli" ;;
                    3) export PLANEXECUTOR_AUTH="browser" ;;
                    4) export PLANEXECUTOR_AUTH="device" ;;
                    *) show_error "Opción inválida. Seleccione un número entre 1 y 4."; continue ;;
                esac
                save_auth_config
                echo -e "${GREEN}✅ Forma de conexión: $(auth_mode_label)${NC}"
                ;;
            2)
                echo ""
                echo -e "${CYAN}Tenant actual: ${PLANEXECUTOR_TENANT_ID:-(no fijado)}${NC}"
                read -p "Pegue el Directory ID (vacío para limpiar): " new_tenant
                new_tenant=$(echo "$new_tenant" | tr -d '[:space:]')
                if [ -z "$new_tenant" ]; then
                    unset PLANEXECUTOR_TENANT_ID
                    echo -e "${YELLOW}Tenant limpiado.${NC}"
                elif [[ "$new_tenant" =~ ^[A-Za-z0-9.-]+$ ]]; then
                    export PLANEXECUTOR_TENANT_ID="$new_tenant"
                    echo -e "${GREEN}✅ Tenant: $new_tenant${NC}"
                else
                    show_error "ID de tenant inválido."
                    continue
                fi
                save_auth_config
                ;;
            3)
                do_login_now
                ;;
            4)
                test_connection_now
                ;;
            0) echo ""; return 0 ;;
            *) show_error "Opción inválida. Seleccione un número entre 0 y 4." ;;
        esac
    done
}

# Consola Windows (cp1252) + logs con emoji: UTF-8 en el python hijo.
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8

# Recuerda el último login (modo + tenant) entre sesiones
load_auth_config

# Activación temprana best-effort (el chequeo real con fallback portable
# vive en check_and_activate_venv): no abortar si el venv aún no existe.
if [ -f "myenv3.12/bin/activate" ]; then
    # shellcheck disable=SC1091
    source myenv3.12/bin/activate
elif [ -f "myenv3.12/Scripts/activate" ]; then
    # shellcheck disable=SC1091
    source myenv3.12/Scripts/activate
fi


# Función para mostrar el header
show_header() {
    echo -e "${BLUE}╔══════════════════════════════════════════════════╗${NC}"
    echo -e "${BLUE}║${NC}               ${PURPLE}🚀 PLAN EXECUTOR${NC}                ${BLUE}║${NC}"
    echo -e "${BLUE}║${NC}                   ${YELLOW}MENÚ PRINCIPAL${NC}                ${BLUE}║${NC}"
    echo -e "${BLUE}╠══════════════════════════════════════════════════╣${NC}"
    if [ -n "$VIRTUAL_ENV" ]; then
        echo -e "${BLUE}║${NC} ${GREEN}🐍 Entorno:${NC} $(basename $VIRTUAL_ENV) ${GREEN}✓${NC}                     ${BLUE}║${NC}"
    else
        echo -e "${BLUE}║${NC} ${RED}🐍 Entorno: No activado${NC}                     ${BLUE}║${NC}"
    fi
    echo -e "${BLUE}║${NC} ${CYAN}📁 Workspace:${NC} workspace/                       ${BLUE}║${NC}"
    echo -e "${BLUE}║${NC} ${YELLOW}🔑 Conexión:${NC} $(auth_mode_label)                  ${BLUE}║${NC}"
    echo -e "${BLUE}║${NC} ${YELLOW}🏢 Tenant:${NC} $(current_tenant_label)                        ${BLUE}║${NC}"
    echo -e "${BLUE}╚══════════════════════════════════════════════════╝${NC}"
    echo ""
}

# Función para mostrar error
show_error() {
    echo -e "${RED}Error: $1${NC}"
}

# Función para mostrar éxito
show_success() {
    echo -e "${GREEN}$1${NC}"
}

# Función para mostrar información
show_info() {
    echo -e "${YELLOW}$1${NC}"
}

# Opciones dinámicas del submenú de templates (cargadas desde Templates/1-Menu/Menu.yaml)
TEMPLATE_MENU_OPTIONS=()

# Función para resolver ruta del template (prioriza Templates/2-Patterns)
resolve_template_dir() {
    local template_file="$1"
    local candidate=""

    # Prioridad: carpeta de patrones dinámicos
    if [ -d "Templates/2-Patterns/$template_file" ]; then
        echo "Templates/2-Patterns/$template_file"
        return 0
    fi

    # Compatibilidad con estructuras antiguas
    if [ -d "Templates/$template_file" ]; then
        echo "Templates/$template_file"
        return 0
    fi

    case "$template_file" in
        GetObj)
            echo "Templates/GetObj"
            return 0
            ;;
        MatrizAccesos)
            echo "Templates/accesos"
            return 0
            ;;
    esac

    return 1
}

# Carga opciones de menú dinámico desde YAML
load_template_menu_options() {
    local menu_file="Templates/1-Menu/Menu.yaml"
    TEMPLATE_MENU_OPTIONS=()

    if [ ! -f "$menu_file" ]; then
        show_error "No se encontró $menu_file"
        return 1
    fi

    local current_key=""
    local current_name=""
    local current_description=""
    local current_template_file=""

    while IFS= read -r raw_line || [ -n "$raw_line" ]; do
        local line
        line=$(echo "$raw_line" | sed 's/^[[:space:]]*//;s/[[:space:]]*$//')

        # Ignorar comentarios y líneas vacías
        if [ -z "$line" ] || [[ "$line" =~ ^# ]]; then
            continue
        fi

        # Inicio de un nuevo bloque de item YAML: "- key: ..." o "- name: ..."
        if [[ "$line" =~ ^-[[:space:]]+ ]]; then
            # Guardar el bloque anterior si es válido
            if [ -n "$current_key" ] && [ -n "$current_template_file" ]; then
                TEMPLATE_MENU_OPTIONS+=("$current_key|$current_name|$current_template_file|$current_description")
            fi

            # Reset para el nuevo bloque
            current_key=""
            current_name=""
            current_description=""
            current_template_file=""

            # Quitar prefijo "- " para procesar como campo normal
            line="${line#- }"
        fi

        if [[ "$line" =~ ^key:[[:space:]]*(.*)$ ]]; then
            current_key=$(echo "${BASH_REMATCH[1]}" | sed 's/^"//;s/"$//' | tr '[:lower:]' '[:upper:]')
        elif [[ "$line" =~ ^name:[[:space:]]*(.*)$ ]]; then
            current_name=$(echo "${BASH_REMATCH[1]}" | sed 's/^"//;s/"$//')
        elif [[ "$line" =~ ^description:[[:space:]]*(.*)$ ]]; then
            current_description=$(echo "${BASH_REMATCH[1]}" | sed 's/^"//;s/"$//')
        elif [[ "$line" =~ ^template_file:[[:space:]]*(.*)$ ]]; then
            current_template_file=$(echo "${BASH_REMATCH[1]}" | sed 's/^"//;s/"$//')
        fi
    done < "$menu_file"

    # Guardar el último bloque si es válido
    if [ -n "$current_key" ] && [ -n "$current_template_file" ]; then
        TEMPLATE_MENU_OPTIONS+=("$current_key|$current_name|$current_template_file|$current_description")
    fi

    if [ ${#TEMPLATE_MENU_OPTIONS[@]} -eq 0 ]; then
        show_error "No se pudieron cargar opciones válidas desde $menu_file"
        return 1
    fi

    return 0
}

# Crea un proyecto copiando un template de carpeta
create_new_project_from_template() {
    local template_file="$1"
    local menu_name="$2"

    local template_dir
    if ! template_dir=$(resolve_template_dir "$template_file"); then
        show_error "No se encontró el template '$template_file' en Templates/2-Patterns ni rutas de compatibilidad."
        echo ""
        read -p "Presione Enter para volver al menú principal..."
        show_menu
        return
    fi

    if [ ! -f "$template_dir/Plan.yml" ]; then
        show_error "El template '$template_dir' no contiene Plan.yml"
        echo ""
        read -p "Presione Enter para volver al menú principal..."
        show_menu
        return
    fi

    echo ""
    echo -e "${BLUE}================================================${NC}"
    echo -e "${BLUE}      CREAR NUEVO PROYECTO DESDE TEMPLATE${NC}"
    echo -e "${BLUE}================================================${NC}"
    echo -e "${YELLOW}Plantilla:${NC} $menu_name"
    echo -e "${YELLOW}Ruta:${NC} $template_dir"
    echo ""

    while true; do
        read -p "Ingrese el nombre del nuevo proyecto: " project_name

        if [ -z "$project_name" ]; then
            show_error "El nombre del proyecto no puede estar vacío."
            continue
        fi

        if [ -d "$WORKSPACE_DIR/$project_name" ]; then
            show_error "El proyecto '$project_name' ya existe."
            continue
        fi

        if [[ ! "$project_name" =~ ^[a-zA-Z0-9_-]+$ ]]; then
            show_error "El nombre debe contener solo letras, números, guiones (-) y guiones bajos (_)."
            continue
        fi

        break
    done

    mkdir -p "$WORKSPACE_DIR/$project_name"
    cp -R "$template_dir"/. "$WORKSPACE_DIR/$project_name/"

    # Ajustar identificador de proyecto en el Plan (portable GNU/BSD)
    sed -i.bak "s|VB-XXXX|$project_name|g" "$WORKSPACE_DIR/$project_name/Plan.yml"
    rm -f "$WORKSPACE_DIR/$project_name/Plan.yml.bak"
    sed -i.bak "s|^TK:[[:space:]]*.*|TK: $project_name|" "$WORKSPACE_DIR/$project_name/Plan.yml"
    rm -f "$WORKSPACE_DIR/$project_name/Plan.yml.bak"

    echo ""
    show_success "✓ Proyecto '$project_name' creado exitosamente"
    show_info "Template aplicado: $template_dir"
    show_info "Ubicación: $WORKSPACE_DIR/$project_name"
    echo ""
    read -p "Presione Enter para volver al menú principal..."
    show_menu
}

# Submenú dinámico de templates (opción B del menú principal)
show_dynamic_template_menu() {
    if ! load_template_menu_options; then
        echo ""
        read -p "Presione Enter para volver al menú principal..."
        show_menu
        return
    fi

    while true; do
        echo ""
        echo -e "${PURPLE}╔══════════════════════════════════════════════════════════════════════════════════╗${NC}"
        echo -e "${PURPLE}║${NC}                      ${CYAN}📚 MENÚ DINÁMICO DE TEMPLATES${NC}                      ${PURPLE}║${NC}"
        echo -e "${PURPLE}╠══════════════════════════════════════════════════════════════════════════════════╣${NC}"

        for option in "${TEMPLATE_MENU_OPTIONS[@]}"; do
            IFS='|' read -r key name template_file description <<< "$option"
            echo -e "${PURPLE}║${NC} ${BLUE}$key)${NC} ${GREEN}$name${NC}"
            if [ -n "$description" ]; then
                echo -e "${PURPLE}║${NC}    ${CYAN}$description${NC}"
            fi
        done

        echo -e "${PURPLE}║${NC} ${RED}0) 🚪 Volver al menú principal${NC}"
        echo -e "${PURPLE}╚══════════════════════════════════════════════════════════════════════════════════╝${NC}"
        echo ""

        read -p "Seleccione una opción: " template_choice
        template_choice=$(echo "$template_choice" | tr '[:lower:]' '[:upper:]')

        if [ "$template_choice" = "0" ]; then
            show_menu
            return
        fi

        local selected_option=""
        for option in "${TEMPLATE_MENU_OPTIONS[@]}"; do
            IFS='|' read -r key name template_file description <<< "$option"
            if [ "$template_choice" = "$key" ]; then
                selected_option="$option"
                break
            fi
        done

        if [ -n "$selected_option" ]; then
            IFS='|' read -r key name template_file description <<< "$selected_option"
            create_new_project_from_template "$template_file" "$name"
            return
        fi

        show_error "Opción inválida. Seleccione una opción del menú dinámico o 0 para volver."
    done
}

# Función para verificar y activar el entorno virtual
check_and_activate_venv() {
    local venv_path="myenv3.12"
    # El launcher portable (Windows sin admin) deja un python funcional en
    # el PATH: si ya trae las dependencias, se usa tal cual sin activar nada.
    if command -v python >/dev/null 2>&1 && python -c "import pyodbc, azure.identity" 2>/dev/null; then
        echo -e "${GREEN}🐍 Python del PATH con dependencias listas: $(command -v python)${NC}"
        return 0
    fi

    # myenv3.12 creado por setup.sh (bin/) o por setup.ps1 (Scripts/).
    local activate_script="$venv_path/bin/activate"
    [ -f "$venv_path/Scripts/activate" ] && activate_script="$venv_path/Scripts/activate"

    # Verificar si ya está en un entorno virtual
    if [ -n "$VIRTUAL_ENV" ]; then
        echo -e "${GREEN}🐍 Entorno virtual ya activado: $(basename $VIRTUAL_ENV)${NC}"
        return 0
    fi

    # Verificar si existe el entorno virtual
    if [ ! -f "$activate_script" ]; then
        echo -e "${PURPLE}┌────────────────────────────────────────────────────────────${NC}"
        echo -e "${PURPLE}│ ⚠️  ENTORNO VIRTUAL NO ENCONTRADO${NC}"
        echo -e "${PURPLE}├────────────────────────────────────────────────────────────${NC}"
        echo -e "${PURPLE}│${NC} ${RED}El entorno virtual '$venv_path' no existe.${NC}"
        echo -e "${PURPLE}│${NC} ${YELLOW}Por favor, cree el entorno virtual primero:${NC}"
        echo -e "${PURPLE}│${NC}   ${CYAN}python3 -m venv $venv_path${NC}"
        echo -e "${PURPLE}│${NC}   ${CYAN}source $venv_path/bin/activate  (o Scripts/activate en Windows)${NC}"
        echo -e "${PURPLE}│${NC}   ${CYAN}pip install -r requirements.txt${NC}"
        echo -e "${PURPLE}│${NC}   ${CYAN}En Windows sin admin: setup-portable.ps1 + Run-Portable.cmd${NC}"
        echo -e "${PURPLE}└────────────────────────────────────────────────────────────${NC}"
        exit 1
    fi
    
    # Activar el entorno virtual
    echo -e "${CYAN}🔄 Activando entorno virtual...${NC}"
    source "$activate_script"
    
    if [ -n "$VIRTUAL_ENV" ]; then
        echo -e "${GREEN}✅ Entorno virtual activado exitosamente: $(basename $VIRTUAL_ENV)${NC}"
        echo ""
    else
        echo -e "${RED}❌ Error: No se pudo activar el entorno virtual${NC}"
        exit 1
    fi
}

# Verificar si existe el directorio workspace
WORKSPACE_DIR="workspace"
if [ ! -d "$WORKSPACE_DIR" ]; then
    show_error "El directorio '$WORKSPACE_DIR' no existe."
    exit 1
fi

# Verificar si existe el archivo main.py
MAIN_SCRIPT="src/main.py"
if [ ! -f "$MAIN_SCRIPT" ]; then
    show_error "El archivo '$MAIN_SCRIPT' no existe."
    exit 1
fi

# OpenSSL para el driver ODBC (macOS): el driver 18 carga libssl por nombre
# y sin la ruta de brew falla con "OpenSSL library could not be loaded".
# Misma receta que SQLPlanLab/launch.sh. Solo macOS; en Windows/Linux no aplica.
setup_driver_ssl_path() {
    [ "$(uname)" = "Darwin" ] || return 0
    if [ -d "/opt/homebrew/opt/openssl@3/lib" ]; then
        export DYLD_LIBRARY_PATH="/opt/homebrew/opt/openssl@3/lib${DYLD_LIBRARY_PATH:+:$DYLD_LIBRARY_PATH}"
    elif [ -d "/usr/local/opt/openssl@3/lib" ]; then
        export DYLD_LIBRARY_PATH="/usr/local/opt/openssl@3/lib${DYLD_LIBRARY_PATH:+:$DYLD_LIBRARY_PATH}"
    else
        echo -e "${YELLOW}⚠️  No se encontró openssl@3 de Homebrew; el driver ODBC 18 puede fallar con error 08001.${NC}"
    fi
}

# Verificar y activar el entorno virtual
check_and_activate_venv

# Exponer OpenSSL de brew al driver ODBC antes de cualquier python
setup_driver_ssl_path

# Función para detectar procesos concurrentes de Plan Executor
detect_concurrent_processes() {
    local concurrent_pids=$(pgrep -f "python.*main.py" 2>/dev/null || true)
    
    if [ -n "$concurrent_pids" ]; then
        local count=$(echo "$concurrent_pids" | wc -l | tr -d ' ')
        echo ""
        echo -e "${YELLOW}⚠️  ADVERTENCIA: Detectados $count procesos de Plan Executor ejecutándose${NC}"
        echo -e "${YELLOW}   PIDs: $(echo $concurrent_pids | tr '\n' ' ')${NC}"
        echo ""
        echo -e "${CYAN}💡 Opciones disponibles:${NC}"
        echo -e "${WHITE}   1) ${GREEN}Continuar${NC} - Ejecutar en paralelo (puede causar interferencias)"
        echo -e "${WHITE}   2) ${YELLOW}Esperar${NC} - Mostrar estado y esperar a que terminen"
        echo -e "${WHITE}   3) ${RED}Cancelar${NC} - Salir sin ejecutar"
        echo ""
        
        while true; do
            echo -e -n "${WHITE}   Selecciona una opción (1/2/3): ${NC}"
            read -r choice
            
            case $choice in
                1)
                    echo -e "${GREEN}   ✅ Continuando en paralelo...${NC}"
                    echo -e "${YELLOW}   ⚠️  Ten cuidado con las interferencias entre procesos${NC}"
                    echo ""
                    return 0
                    ;;
                2)
                    echo -e "${YELLOW}   ⏳ Esperando a que terminen los procesos...${NC}"
                    while [ -n "$(pgrep -f "python.*main.py" 2>/dev/null)" ]; do
                        local current_pids=$(pgrep -f "python.*main.py" 2>/dev/null | tr '\n' ' ')
                        echo -e "${CYAN}     🔄 Procesos activos: $current_pids${NC}"
                        sleep 5
                    done
                    echo -e "${GREEN}   ✅ Todos los procesos han terminado${NC}"
                    echo ""
                    return 0
                    ;;
                3)
                    echo -e "${RED}   ❌ Operación cancelada${NC}"
                    return 1
                    ;;
                *)
                    echo -e "${RED}   ❌ Opción inválida. Selecciona 1, 2 o 3${NC}"
                    ;;
            esac
        done
    fi
    
    return 0
}

# Función para ejecutar Python con el entorno virtual correcto
execute_python() {
    local script="$1"
    local args="$2"
    
    # Detectar y manejar procesos concurrentes
    if ! detect_concurrent_processes; then
        return 1
    fi
    
    # Verificar que el entorno virtual esté activado
    if [ -z "$VIRTUAL_ENV" ]; then
        echo -e "${RED}❌ Error: El entorno virtual no está activado${NC}"
        echo -e "${YELLOW}Reintentando activación...${NC}"
        check_and_activate_venv
    fi
    
    # Usar python que está disponible en el PATH después de activar el entorno virtual
    local python_cmd="python"
    
    echo -e "${BLUE}🐍 Ejecutando con entorno virtual:${NC} $(basename $VIRTUAL_ENV 2>/dev/null || echo 'N/A')"
    echo -e "${BLUE}📄 Comando:${NC} $python_cmd $script $args"
    echo ""
    
    # Ejecutar el comando
    $python_cmd "$script" $args
}

# Función para mostrar información del entorno virtual
show_venv_info() {
    echo ""
    echo -e "${PURPLE}╔══════════════════════════════════════════════════════════════════════════════════╗${NC}"
    echo -e "${PURPLE}║${NC}                    ${CYAN}🐍 INFORMACIÓN DEL ENTORNO VIRTUAL${NC}                    ${PURPLE}║${NC}"
    echo -e "${PURPLE}╚══════════════════════════════════════════════════════════════════════════════════╝${NC}"
    echo ""
    
    if [ -n "$VIRTUAL_ENV" ]; then
        # Obtener información del entorno virtual
        local venv_name=$(basename "$VIRTUAL_ENV")
        local venv_path="$VIRTUAL_ENV"
        local python_version=$(python --version 2>&1)
        local pip_version=$(pip --version 2>&1 | head -1)
        
        echo -e "${GREEN}┌────────────────────────────────────────────────────────────────────────────────────${NC}"
        echo -e "${GREEN}│ ✅ ENTORNO VIRTUAL ACTIVADO${NC}"
        echo -e "${GREEN}├────────────────────────────────────────────────────────────────────────────────────${NC}"
        echo -e "${GREEN}│${NC} ${YELLOW}📋 Nombre:${NC} $venv_name"
        echo -e "${GREEN}│${NC} ${YELLOW}📁 Ruta:${NC} $venv_path"
        echo -e "${GREEN}│${NC} ${YELLOW}🐍 Versión Python:${NC} $python_version"
        echo -e "${GREEN}│${NC} ${YELLOW}📦 Versión pip:${NC} $pip_version"
        echo -e "${GREEN}└────────────────────────────────────────────────────────────────────────────────────${NC}"
        
        echo ""
        echo -e "${BLUE}📦 PAQUETES INSTALADOS (principales):${NC}"
        echo -e "${CYAN}────────────────────────────────────────────────────────────────────────────────────${NC}"
        
        # Mostrar algunos paquetes importantes
        echo -e "${YELLOW}Verificando paquetes requeridos...${NC}"
        
        local packages=("pandas" "pyodbc" "azure-identity" "colorama" "pyyaml" "BD-SQL-Executor")
        for package in "${packages[@]}"; do
            local version=$(pip show "$package" 2>/dev/null | grep "Version:" | cut -d' ' -f2)
            if [ -n "$version" ]; then
                echo -e "${GREEN}✓${NC} $package: $version"
            else
                echo -e "${RED}✗${NC} $package: No instalado"
            fi
        done
        
        echo ""
        echo -e "${BLUE}💡 COMANDOS ÚTILES:${NC}"
        echo -e "${CYAN}   • Ver todos los paquetes: ${YELLOW}pip list${NC}"
        echo -e "${CYAN}   • Actualizar pip: ${YELLOW}pip install --upgrade pip${NC}"
        echo -e "${CYAN}   • Instalar requirements: ${YELLOW}pip install -r requirements.txt${NC}"
        
    else
        echo -e "${RED}┌────────────────────────────────────────────────────────────────────────────────────${NC}"
        echo -e "${RED}│ ❌ ENTORNO VIRTUAL NO ACTIVADO${NC}"
        echo -e "${RED}├────────────────────────────────────────────────────────────────────────────────────${NC}"
        echo -e "${RED}│${NC} ${YELLOW}⚠️  El entorno virtual no está activo actualmente${NC}"
        echo -e "${RED}│${NC} ${YELLOW}🔧 El script intentará activarlo automáticamente al ejecutar proyectos${NC}"
        echo -e "${RED}└────────────────────────────────────────────────────────────────────────────────────${NC}"
        
        echo ""
        echo -e "${BLUE}💡 PARA ACTIVAR MANUALMENTE:${NC}"
        echo -e "${CYAN}   ${YELLOW}source myenv3.12/bin/activate${NC}"
    fi
    
    echo ""
    read -p "Presione Enter para continuar..."
    echo ""
    show_menu
}
# Función para extraer descripción del Plan.yml
get_project_description() {
    local plan_file="$1"
    if [ -f "$plan_file" ]; then
        # Extraer la descripción usando grep y sed (acepta con/sin acento y typo Descipcion)
        local description=$(grep -i "^Descipci[oó]n:\|^Descripci[oó]n:" "$plan_file" 2>/dev/null | head -1 | sed 's/^[Dd]escipci[oó]n:[[:space:]]*//' | sed 's/^[Dd]escripci[oó]n:[[:space:]]*//')
        echo "$description"
    else
        echo ""
    fi
}
# Obtener lista de carpetas en workspace
get_projects() {
    local projects_info=()
    while IFS= read -r -d '' dir; do
        dirname=$(basename "$dir")
        # Obtener fecha de creación (macOS: birth time, Linux: change time)
        # Usar stat -f %B en macOS, stat -c %Y en Linux
        if stat --version 2>/dev/null | grep -q GNU; then
            # Linux
            created=$(stat -c %Y "$dir")
        else
            # macOS
            created=$(stat -f %B "$dir")
        fi
        projects_info+=("$created|$dirname")
    done < <(find "$WORKSPACE_DIR" -maxdepth 1 -type d ! -path "$WORKSPACE_DIR" -print0 2>/dev/null)

    # Ordenar por fecha de creación ascendente
    IFS=$'\n' sorted=($(for entry in "${projects_info[@]}"; do echo "$entry"; done | sort -n))
    local projects=()
    for entry in "${sorted[@]}"; do
        projects+=("${entry#*|}")
    done
    echo "${projects[@]}"
}

# Función para listar ambientes de BD
list_bd_environments() {
    local ambientes_dir="Templates/0-Ambientes/BD"
    echo ""
    echo -e "${PURPLE}╔══════════════════════════════════════════════════════════════════════╗${NC}"
    echo -e "${PURPLE}║${NC}              ${CYAN}🗄️  AMBIENTES DE BASE DE DATOS${NC}                        ${PURPLE}║${NC}"
    echo -e "${PURPLE}╚══════════════════════════════════════════════════════════════════════╝${NC}"
    echo ""

    if [ ! -d "$ambientes_dir" ]; then
        echo -e "${RED}No se encontró el directorio '$ambientes_dir'${NC}"
        echo ""
        read -p "Presione Enter para continuar..."
        return
    fi

    local files=("$ambientes_dir"/*)
    if [ ${#files[@]} -eq 0 ] || [ ! -e "${files[0]}" ]; then
        echo -e "${YELLOW}No hay ambientes definidos en '$ambientes_dir'${NC}"
        echo ""
        read -p "Presione Enter para continuar..."
        return
    fi

    for file in "$ambientes_dir"/*; do
        local env_name
        env_name=$(basename "$file")
        echo -e "${YELLOW}┌─ ${BLUE}${env_name}${NC}"
        while IFS= read -r line || [ -n "$line" ]; do
            if [[ "$line" =~ ^- ]]; then
                echo -e "${YELLOW}│  ${GREEN}${line}${NC}"
            elif [ -n "$line" ]; then
                echo -e "${YELLOW}│  ${CYAN}▸ ${line}${NC}"
            fi
        done < "$file"
        echo -e "${YELLOW}└────────────────────────────────────────────────────────${NC}"
        echo ""
    done

    read -p "Presione Enter para continuar..."
}

# Función para borrar todos los proyectos
delete_all_projects() {
    echo ""
    echo -e "${RED}================================================${NC}"
    echo -e "${RED}         BORRAR TODOS LOS PROYECTOS${NC}"
    echo -e "${RED}================================================${NC}"
    echo ""
    
    # Obtener lista de proyectos
    local projects=($(get_projects))
    
    if [ ${#projects[@]} -eq 0 ]; then
        show_info "No hay proyectos para borrar en el directorio workspace."
        echo ""
        read -p "Presione Enter para volver al menú principal..."
        show_menu
        return
    fi
    
    echo -e "${YELLOW}⚠️  ADVERTENCIA: Esta acción borrará TODOS los proyectos en workspace${NC}"
    echo ""
    echo -e "${CYAN}Proyectos que serán eliminados:${NC}"
    for project in "${projects[@]}"; do
        echo -e "${RED}  • $project${NC}"
    done
    echo ""
    echo -e "${RED}Esta acción NO se puede deshacer.${NC}"
    echo ""
    
    # Primera confirmación
    read -p "¿Está seguro de que desea continuar? (escriba 'SI' para confirmar): " first_confirm
    
    if [ "$first_confirm" != "SI" ]; then
        show_info "Operación cancelada."
        echo ""
        read -p "Presione Enter para volver al menú principal..."
        show_menu
        return
    fi
    
    # Segunda confirmación con el número de proyectos
    echo ""
    echo -e "${RED}CONFIRMACIÓN FINAL:${NC}"
    echo -e "${YELLOW}Se eliminarán ${#projects[@]} proyecto(s) permanentemente.${NC}"
    echo ""
    read -p "Para confirmar, escriba exactamente 'BT': " final_confirm
    
    if [ "$final_confirm" != "BT" ]; then
        show_info "Operación cancelada."
        echo ""
        read -p "Presione Enter para volver al menú principal..."
        show_menu
        return
    fi
    
    # Proceder con el borrado
    echo ""
    echo -e "${BLUE}Procediendo con la eliminación...${NC}"
    echo ""
    
    local success_count=0
    local error_count=0
    
    for project in "${projects[@]}"; do
        echo -e "${CYAN}Eliminando proyecto: $project${NC}"

        # Defensa: solo nombres simples (get_projects devuelve basenames,
        # pero nunca borrar ante un valor inesperado con ruta)
        if [[ ! "$project" =~ ^[a-zA-Z0-9_-]+$ ]]; then
            echo -e "${RED}  ✗ Nombre inválido, se omite: $project${NC}"
            ((error_count++))
            continue
        fi

        if rm -rf -- "$WORKSPACE_DIR/$project"; then
            echo -e "${GREEN}  ✓ $project eliminado exitosamente${NC}"
            ((success_count++))
        else
            echo -e "${RED}  ✗ Error al eliminar $project${NC}"
            ((error_count++))
        fi
    done
    
    echo ""
    echo -e "${BLUE}================================================${NC}"
    echo -e "${BLUE}              RESUMEN DE ELIMINACIÓN${NC}"
    echo -e "${BLUE}================================================${NC}"
    echo -e "${GREEN}Proyectos eliminados exitosamente: $success_count${NC}"
    if [ $error_count -gt 0 ]; then
        echo -e "${RED}Proyectos con errores: $error_count${NC}"
    fi
    echo ""
    
    if [ $success_count -gt 0 ]; then
        show_success "✓ Operación completada"
    fi
    
    echo ""
    read -p "Presione Enter para volver al menú principal..."
    show_menu
}

# Función para crear un nuevo proyecto MatrizAccesos
crear_nuevo_proyecto_matrizaccesos() {
    echo -e "${GREEN}=== Crear Nuevo Proyecto (MatrizAccesos) ===${NC}"
    echo ""

    # Solicitar nombre del proyecto
    while true; do
        read -p "Ingrese el nombre del nuevo proyecto [ej: ACCESOS_2026]: " proyecto_nombre

        if [ -z "$proyecto_nombre" ]; then
            echo -e "${RED}Error: Debe ingresar un nombre para el proyecto${NC}"
            continue
        fi

        if [ -d "workspace/$proyecto_nombre" ]; then
            echo -e "${RED}Error: El proyecto '$proyecto_nombre' ya existe en workspace/${NC}"
            continue
        fi

        if [[ ! "$proyecto_nombre" =~ ^[a-zA-Z0-9_-]+$ ]]; then
            echo -e "${RED}Error: El nombre debe contener solo letras, números, guiones (-) y guiones bajos (_)${NC}"
            continue
        fi

        break
    done

    # Crear directorio del proyecto
    mkdir -p "workspace/$proyecto_nombre"

    # Copiar todos los archivos del template de accesos
    cp Templates/accesos/*.sql "workspace/$proyecto_nombre/" 2>/dev/null || true
    cp Templates/accesos/Plan.yml "workspace/$proyecto_nombre/Plan.yml"

    # Reemplazar el TK en el Plan.yml copiado (portable GNU/BSD)
    sed -i.bak "s|^TK: .*|TK: $proyecto_nombre|" "workspace/$proyecto_nombre/Plan.yml"
    rm -f "workspace/$proyecto_nombre/Plan.yml.bak"

    echo ""
    echo -e "${GREEN}✓ Proyecto '$proyecto_nombre' creado exitosamente${NC}"
    echo -e "${GREEN}✓ Template: Templates/accesos/Plan.yml (14 pasos, NNNN + PPPP)${NC}"
    echo -e "${GREEN}✓ Ubicación: workspace/$proyecto_nombre${NC}"
    echo -e "${CYAN}💡 Selecciona el proyecto en el menú para ejecutarlo.${NC}"
    echo ""

    read -p "Presione Enter para volver al menú principal..."
    show_menu
}

# Función para crear un nuevo proyecto GrandAccess
crear_nuevo_proyecto_grandaccess() {
    echo -e "${GREEN}=== Crear Nuevo Proyecto (GrandAccess) ===${NC}"
    
    # Listar las opciones de BD disponibles
    echo "Seleccione la base de datos:"
    bd_options=()
    for bd_file in Templates/0-Ambientes/BD/*; do
        if [ -f "$bd_file" ]; then
            bd_name=$(basename "$bd_file")
            bd_options+=("$bd_name")
        fi
    done
    
    if [ ${#bd_options[@]} -eq 0 ]; then
        echo -e "${RED}Error: No se encontraron opciones de BD en Templates/0-Ambientes/BD/${NC}"
        echo ""
        read -p "Presione Enter para volver al menú principal..."
        show_menu
        return 1
    fi
    
    select bd_choice in "${bd_options[@]}"; do
        if [ -n "$bd_choice" ]; then
            echo "Seleccionaste: $bd_choice"
            break
        else
            echo "Opción inválida. Intenta de nuevo."
        fi
    done
    
    # Leer ambientes disponibles desde el archivo seleccionado
    config_file="Templates/0-Ambientes/BD/$bd_choice"
    echo "Leyendo configuración desde: $config_file"
    
    # Extraer nombres de ambientes (líneas que no empiezan con - ni están vacías)
    ambiente_options=()
    while IFS= read -r line || [ -n "$line" ]; do
        # Remover espacios en blanco al inicio y final
        line=$(echo "$line" | sed 's/^[[:space:]]*//;s/[[:space:]]*$//')
        # Si la línea no está vacía y no empieza con -, es un nombre de ambiente
        if [[ -n "$line" && ! "$line" =~ ^- ]]; then
            ambiente_options+=("$line")
        fi
    done < "$config_file"
    
    if [ ${#ambiente_options[@]} -eq 0 ]; then
        echo -e "${RED}Error: No se encontraron ambientes en $config_file${NC}"
        echo ""
        read -p "Presione Enter para volver al menú principal..."
        show_menu
        return 1
    fi
    
    echo "Seleccione el ambiente:"
    select ambiente in "${ambiente_options[@]}"; do
        if [ -n "$ambiente" ]; then
            echo "Ambiente seleccionado: $ambiente"
            break
        else
            echo "Opción inválida. Intenta de nuevo."
        fi
    done
    
    # Solicitar nombre del proyecto
    while true; do
        read -p "Ingrese el nombre del nuevo proyecto: " proyecto_nombre
        
        if [ -z "$proyecto_nombre" ]; then
            echo -e "${RED}Error: Debe ingresar un nombre para el proyecto${NC}"
            continue
        fi
        
        # Verificar si el proyecto ya existe
        if [ -d "workspace/$proyecto_nombre" ]; then
            echo -e "${RED}Error: El proyecto '$proyecto_nombre' ya existe en workspace/${NC}"
            continue
        fi
        
        # Validar nombre del proyecto
        if [[ ! "$proyecto_nombre" =~ ^[a-zA-Z0-9_-]+$ ]]; then
            echo -e "${RED}Error: El nombre debe contener solo letras, números, guiones (-) y guiones bajos (_)${NC}"
            continue
        fi
        
        break
    done
    
    # Crear directorio del proyecto
    mkdir -p "workspace/$proyecto_nombre"
    
    # Copiar archivos de GrandAccess
    cp Templates/GrandAccess/* "workspace/$proyecto_nombre/"
    
    # Extraer valores de servidor y base de datos para el ambiente seleccionado
    servidor=""
    basedatos=""
    
    # Leer el archivo línea por línea para encontrar la sección del ambiente
    in_target_section=false
    while IFS= read -r line || [ -n "$line" ]; do
        # Remover espacios en blanco al inicio y final
        line=$(echo "$line" | sed 's/^[[:space:]]*//;s/[[:space:]]*$//')
        
        # Si encontramos el ambiente objetivo
        if [ "$line" = "$ambiente" ]; then
            in_target_section=true
            continue
        fi
        
        # Si estamos en la sección objetivo y encontramos otra sección (línea que no empieza con -), salir
        if [ "$in_target_section" = true ] && [[ -n "$line" && ! "$line" =~ ^- ]]; then
            break
        fi
        
        # Si estamos en la sección objetivo, extraer valores
        if [ "$in_target_section" = true ] && [[ "$line" =~ ^- ]]; then
            if [[ "$line" =~ Servidor:[[:space:]]*(.+) ]]; then
                servidor=$(echo "${BASH_REMATCH[1]}" | sed 's/^[[:space:]]*//;s/[[:space:]]*$//')
            elif [[ "$line" =~ BaseDatos:[[:space:]]*(.+) ]]; then
                basedatos=$(echo "${BASH_REMATCH[1]}" | sed 's/^[[:space:]]*//;s/[[:space:]]*$//')
            fi
        fi
    done < "$config_file"
    
    # Verificar que se extrajeron los valores
    if [ -z "$servidor" ] || [ -z "$basedatos" ]; then
        echo -e "${RED}Error: No se pudieron extraer los valores de Servidor y BaseDatos para $ambiente${NC}"
        echo "Servidor encontrado: '$servidor'"
        echo "BaseDatos encontrada: '$basedatos'"
        rm -rf -- "workspace/$proyecto_nombre"  # $proyecto_nombre ya validado arriba ^[a-zA-Z0-9_-]+$
        echo ""
        read -p "Presione Enter para volver al menú principal..."
        show_menu
        return 1
    fi
    
    echo ""
    echo -e "${YELLOW}DEBUG: Valores extraídos:${NC}"
    echo -e "${YELLOW}  Ambiente seleccionado: '$ambiente'${NC}"  
    echo -e "${YELLOW}  Servidor extraído: '$servidor'${NC}"
    echo -e "${YELLOW}  BaseDatos extraída: '$basedatos'${NC}"
    echo ""
    
    # Reemplazar valores en Plan.yml (portable GNU/BSD)
    sed -i.bak "s|TK: VB-XXXX|TK: $proyecto_nombre|g" "workspace/$proyecto_nombre/Plan.yml"
    rm -f "workspace/$proyecto_nombre/Plan.yml.bak"
    sed -i.bak "s|- Servidor:  server\.database\.windows\.net|- Servidor:  $servidor|g" "workspace/$proyecto_nombre/Plan.yml"
    rm -f "workspace/$proyecto_nombre/Plan.yml.bak"
    sed -i.bak "s|- BaseDatos: database|- BaseDatos: $basedatos|g" "workspace/$proyecto_nombre/Plan.yml"
    rm -f "workspace/$proyecto_nombre/Plan.yml.bak"
    
    echo ""
    echo -e "${GREEN}✓ Proyecto '$proyecto_nombre' creado exitosamente${NC}"
    echo -e "${GREEN}✓ Configurado para $bd_choice - $ambiente${NC}"
    echo -e "${GREEN}✓ Servidor: $servidor${NC}"
    echo -e "${GREEN}✓ Base de datos: $basedatos${NC}"
    echo -e "${GREEN}✓ Ubicación: workspace/$proyecto_nombre${NC}"
    echo ""
    
    read -p "Presione Enter para volver al menú principal..."
    show_menu
}

# Función para crear un nuevo proyecto
create_new_project() {
    local project_type="$1"
    
    echo ""
    echo -e "${BLUE}================================================${NC}"
    echo -e "${BLUE}           CREAR NUEVO PROYECTO${NC}"
    echo -e "${BLUE}================================================${NC}"
    echo ""
    
    # Solicitar nombre del proyecto
    while true; do
        read -p "Ingrese el nombre del nuevo proyecto: " project_name
        
        if [ -z "$project_name" ]; then
            show_error "El nombre del proyecto no puede estar vacío."
            continue
        fi
        
        # Verificar si el proyecto ya existe
        if [ -d "$WORKSPACE_DIR/$project_name" ]; then
            show_error "El proyecto '$project_name' ya existe."
            continue
        fi
        
        # Validar nombre (solo letras, números, guiones y guiones bajos)
        if [[ ! "$project_name" =~ ^[a-zA-Z0-9_-]+$ ]]; then
            show_error "El nombre debe contener solo letras, números, guiones (-) y guiones bajos (_)."
            continue
        fi
        
        break
    done
    
    echo ""
    show_info "Creando proyecto: $project_name"
    echo ""
    
    case "$project_type" in
        "sql")
            show_info "Tipo: Proyecto SQL estándar"
            echo -e "${BLUE}Ejecutando:${NC} bash Scripts/CreateFile.sh $project_name"
            echo ""
            
            if bash Scripts/CreateFile.sh "$project_name"; then
                echo ""
                show_success "✓ Proyecto SQL '$project_name' creado exitosamente"
            else
                echo ""
                show_error "✗ Error al crear el proyecto SQL"
            fi
            ;;
        "getobj")
            show_info "Tipo: Proyecto GetObj"
            echo -e "${BLUE}Ejecutando:${NC} bash Scripts/CreateFile.sh.GetObj.sh $project_name"
            echo ""
            
            if bash Scripts/CreateFile.sh.GetObj.sh "$project_name"; then
                echo ""
                show_success "✓ Proyecto GetObj '$project_name' creado exitosamente"
            else
                echo ""
                show_error "✗ Error al crear el proyecto GetObj"
            fi
            ;;
        "both")
            show_info "Tipo: Proyecto completo (SQL + GetObj)"
            echo -e "${BLUE}Ejecutando:${NC} bash Scripts/CreateFile.sh $project_name"
            echo ""
            
            if bash Scripts/CreateFile.sh "$project_name"; then
                echo ""
                show_success "✓ Parte SQL creada exitosamente"
                echo ""
                echo -e "${BLUE}Ejecutando:${NC} bash Scripts/CreateFile.sh.GetObj.sh $project_name"
                echo ""
                
                if bash Scripts/CreateFile.sh.GetObj.sh "$project_name"; then
                    echo ""
                    show_success "✓ Proyecto completo '$project_name' creado exitosamente"
                else
                    echo ""
                    show_error "✗ Error al crear la parte GetObj del proyecto"
                fi
            else
                echo ""
                show_error "✗ Error al crear la parte SQL del proyecto"
            fi
            ;;
    esac
    
    echo ""
    read -p "Presione Enter para volver al menú principal..."
    show_menu
}

# Función para mostrar el menú de acciones del proyecto
show_project_menu() {
    local selected_project="$1"
    local plan_param="$2"
    local project_description="$3"
    
    while true; do
        echo ""
        echo -e "${BLUE}================================================${NC}"
        echo -e "${BLUE}      PROYECTO SELECCIONADO: $selected_project${NC}"
        echo -e "${BLUE}================================================${NC}"
        if [ -n "$project_description" ]; then
            echo -e "${YELLOW}Descripción:${NC} $project_description"
        else
            echo -e "${YELLOW}Descripción:${NC} (sin descripción)"
        fi
        echo ""
        echo -e "${GREEN}1) Ejecutar${NC} - Ejecutar el plan del proyecto"
        echo -e "${YELLOW}2) Archivar${NC} - Mover proyecto a historial"
        echo -e "${YELLOW}3) Limpiar Resultados${NC} - Eliminar archivos de resultado"
        echo -e "${BLUE}4) Volver al menú principal${NC}"
        echo -e "${RED}0) Salir${NC}"
        echo ""
        
        read -p "Seleccione una opción (0-4): " action_choice
        
        case "$action_choice" in
            1)
                # Ejecutar proyecto
                echo -e "${PURPLE}┌────────────────────────────────────────────────────────────${NC}"
                echo -e "${PURPLE}│ 🚀 EJECUTANDO PROYECTO${NC}"
                echo -e "${PURPLE}├────────────────────────────────────────────────────────────${NC}"
                echo -e "${PURPLE}│${NC} ${GREEN}📋 Proyecto:${NC} $selected_project"
                echo -e "${PURPLE}│${NC} ${GREEN}📄 Script:${NC} $MAIN_SCRIPT"
                echo -e "${PURPLE}│${NC} ${GREEN}⚙️  Parámetros:${NC} --plan $plan_param"
                echo -e "${PURPLE}└────────────────────────────────────────────────────────────${NC}"
                echo ""
                
                if execute_python "$MAIN_SCRIPT" "--plan $plan_param"; then
                    echo ""
                    echo -e "${GREEN}┌────────────────────────────────────────────────────────────${NC}"
                    echo -e "${GREEN}│ ✅ EJECUCIÓN EXITOSA${NC}"
                    echo -e "${GREEN}│${NC} ${YELLOW}El proyecto se ejecutó correctamente${NC}"
                    echo -e "${GREEN}└────────────────────────────────────────────────────────────${NC}"
                else
                    echo ""
                    echo -e "${RED}┌────────────────────────────────────────────────────────────${NC}"
                    echo -e "${RED}│ ❌ ERROR EN LA EJECUCIÓN${NC}"
                    echo -e "${RED}│${NC} ${YELLOW}Revise los logs para más información${NC}"
                    echo -e "${RED}└────────────────────────────────────────────────────────────${NC}"
                fi
                
                echo ""
                read -p "Presione Enter para continuar..."
                ;;
            2)
                # Archivar proyecto
                show_info "Archivando proyecto: $selected_project"
                echo ""
                echo -e "${BLUE}Ejecutando comando:${NC} bash Scripts/MoveToHistory.sh $selected_project"
                echo ""
                
                if bash Scripts/MoveToHistory.sh "$selected_project"; then
                    echo ""
                    show_success "✓ Proyecto archivado exitosamente"
                    echo ""
                    read -p "Presione Enter para volver al menú principal..."
                    show_menu
                    return
                else
                    echo ""
                    show_error "✗ Error al archivar el proyecto"
                fi
                
                echo ""
                read -p "Presione Enter para continuar..."
                ;;
            3)
                # Limpiar resultados
                show_info "Limpiando resultados de: $selected_project"
                echo ""
                echo -e "${BLUE}Ejecutando comando:${NC} bash Scripts/LimpiarResult.sh $selected_project"
                echo ""
                
                if bash Scripts/LimpiarResult.sh "$selected_project"; then
                    echo ""
                    show_success "✓ Resultados limpiados exitosamente"
                else
                    echo ""
                    show_error "✗ Error al limpiar resultados"
                fi
                
                echo ""
                read -p "Presione Enter para continuar..."
                ;;
            4)
                # Volver al menú principal
                show_menu
                return
                ;;
            0)
                # Salir
                show_info "Saliendo..."
                exit 0
                ;;
            *)
                show_error "Opción inválida. Por favor seleccione un número entre 0 y 4."
                ;;
        esac
    done
}

# Función principal del menú
show_menu() {
    local projects=($(get_projects))
    
    if [ ${#projects[@]} -eq 0 ]; then
        show_header
        show_info "No se encontraron proyectos en el directorio '$WORKSPACE_DIR'."
        echo ""
        echo -e "${YELLOW}¿Qué desea hacer?${NC}"
        echo ""
        echo -e "${GREEN}A) Crear Nuevo Proyecto (SQL)${NC}"
        echo -e "${GREEN}B) Crear Nuevo Proyecto Template${NC}"
        echo -e "${BLUE}C) 🗄️  Listar Ambientes BD${NC}"
        echo -e "${GREEN}D) 🐍 Información del Entorno Virtual${NC}"
        echo -e "${YELLOW}E) 🔑 Forma de Conexión${NC}"
        echo -e "${CYAN}R) 🔄 Recargar menú${NC}"
        echo -e "${RED}P) 🗑️ Borrar Todos los Proyectos${NC}"
        echo -e "${RED}0) Salir${NC}"
        echo ""
        
        while true; do
            read -p "$(echo -e ${CYAN}Seleccione una opción: ${NC})" choice
            
            case $choice in
                0)
                    show_info "Saliendo del programa..."
                    exit 0
                    ;;
                [Dd])
                    show_venv_info
                    return
                    ;;
                [Ee])
                    select_auth_mode
                    show_menu
                    return
                    ;;
                [Aa])
                    create_new_project "sql"
                    return
                    ;;
                [Bb])
                    show_dynamic_template_menu
                    return
                    ;;
                [Cc])
                    list_bd_environments
                    show_menu
                    return
                    ;;
                [Rr])
                    show_menu
                    return
                    ;;
                [Pp])
                    delete_all_projects
                    return
                    ;;
                *)
                    show_error "Opción inválida. Por favor seleccione 0, A, B, C, D, E, R o P."
                    ;;
            esac
        done
        return
    fi
    
    show_header
    show_info "Proyectos disponibles:"
    echo ""
    
    # Mostrar opciones numeradas
    for i in "${!projects[@]}"; do
        local project="${projects[$i]}"
        local plan_file="$WORKSPACE_DIR/$project/Plan.yml"
        
        if [ -f "$plan_file" ]; then
            local description=$(get_project_description "$plan_file")
            if [ -n "$description" ]; then
                echo -e "${GREEN}$((i+1))) ${projects[$i]}${NC} ✓ ${CYAN}--> ${description}${NC}"
            else
                echo -e "${GREEN}$((i+1))) ${projects[$i]}${NC} ✓"
            fi
        else
            echo -e "${YELLOW}$((i+1))) ${projects[$i]}${NC} ${RED}(Plan.yml no encontrado)${NC}"
        fi
    done
    
    echo ""
    echo -e "${PURPLE}────────────────────────────────────────────────────────${NC}"
    echo -e "${CYAN}D) 🐍 Información del Entorno Virtual${NC}"
    echo -e "${YELLOW}E) 🔑 Forma de Conexión${NC}"
    echo -e "${BLUE}A) 📁 Crear Nuevo Proyecto (SQL)${NC}"
    echo -e "${BLUE}B) 🔧 Crear Nuevo Proyecto Template${NC}"
    echo -e "${BLUE}C) 🗄️  Listar Ambientes BD${NC}"
    echo -e "${CYAN}R) 🔄 Recargar menú${NC}"
    echo -e "${RED}P) 🗑️ Borrar Todos los Proyectos${NC}"
    echo -e "${RED}0) 🚪 Salir${NC}"
    echo ""
    
    # Leer selección del usuario
    while true; do
        read -p "Seleccione una opción (0-${#projects[@]} o A, B, C, D, E, R, P): " choice

        # Si es número, procesar como número
        if [[ "$choice" =~ ^[0-9]+$ ]]; then
            if [ "$choice" -eq 0 ]; then
                show_info "Saliendo..."
                exit 0
            elif [ "$choice" -ge 1 ] && [ "$choice" -le ${#projects[@]} ]; then
                local selected_project="${projects[$((choice-1))]}"
                local plan_file="$WORKSPACE_DIR/$selected_project/Plan.yml"
                local plan_param="$selected_project/Plan.yml"

                # Verificar si existe Plan.yml
                if [ ! -f "$plan_file" ]; then
                    show_error "El archivo Plan.yml no existe en '$WORKSPACE_DIR/$selected_project/'."
                    echo ""
                    continue
                fi

                # Mostrar menú de acciones para el proyecto seleccionado
                local project_description
                project_description=$(get_project_description "$plan_file")
                show_project_menu "$selected_project" "$plan_param" "$project_description"
                return
            else
                show_error "Opción inválida. Por favor seleccione un número entre 0 y ${#projects[@]} o A, B, D, E, R, P."
            fi
        elif [[ "$choice" =~ ^[Aa]$ ]]; then
            # Crear nuevo proyecto SQL
            create_new_project "sql"
            return
        elif [[ "$choice" =~ ^[Bb]$ ]]; then
            # Abrir menú dinámico de templates
            show_dynamic_template_menu
            return
        elif [[ "$choice" =~ ^[Cc]$ ]]; then
            # Listar ambientes de BD
            list_bd_environments
            show_menu
            return
        elif [[ "$choice" =~ ^[Dd]$ ]]; then
            # Mostrar información del entorno virtual
            show_venv_info
            return
        elif [[ "$choice" =~ ^[Ee]$ ]]; then
            # Elegir forma de conexión (MFA)
            select_auth_mode
            show_menu
            return
        elif [[ "$choice" =~ ^[Rr]$ ]]; then
            # Recargar menú
            show_menu
            return
        elif [[ "$choice" =~ ^[Pp]$ ]]; then
            # Borrar todos los proyectos
            delete_all_projects
            return
        else
            show_error "Por favor ingrese un número válido o una letra (A, B, C, D, E, R, P)."
        fi
    done
}

# Función principal
main() {
    # Verificar que estamos en el directorio correcto
    if [ ! -d "workspace" ] || [ ! -f "src/main.py" ]; then
        show_error "Este script debe ejecutarse desde el directorio raíz del proyecto PlanExecutor."
        show_info "Directorio actual: $(pwd)"
        exit 1
    fi
    
    show_menu
}

# Manejo de señales para salida limpia
trap 'echo ""; show_info "Operación cancelada por el usuario."; exit 130' INT TERM

# Ejecutar función principal
main "$@"