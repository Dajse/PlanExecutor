import yaml
import glob
import os
import csv
import tempfile
import shutil
from BD_SQL_Executor import sql_execute
import importlib
import GenertateCSVv1_PRD
importlib.reload(GenertateCSVv1_PRD)
from GenertateCSVv1_PRD import auto_detect_query_type, detect_file_encoding
from colorama import init, Fore, Style
import argparse
import subprocess
import sys
from io import StringIO
import re
import time
from datetime import datetime
import signal
try:
    from platform_compat import (
        is_windows,
        build_python_command,
        build_shell_command,
        format_command_for_log,
        other_pids,
        ensure_utf8_stdio,
    )
except ImportError:  # ejecutado como src/main.py desde la raíz
    from src.platform_compat import (
        is_windows,
        build_python_command,
        build_shell_command,
        format_command_for_log,
        other_pids,
        ensure_utf8_stdio,
    )

# Consola Windows (cp1252) + logs con emoji = UnicodeEncodeError: UTF-8 aquí.
ensure_utf8_stdio()

workspace = ""
interactive_mode = True  # Variable para controlar si se pide confirmación
auto_execute_all = False  # Variable para controlar si se ejecutan todos los pasos automáticamente
confirm_each_script = False  # Variable para confirmar cada script antes de ejecutar
execution_details = {}  # Variable global para almacenar detalles de ejecución
console_output = []  # Lista para capturar toda la salida de consola
capturing_output = False  # Flag para controlar cuándo capturar
debug_mode = False  # Variable global para controlar mensajes debug
execution_timestamp = ""  # Timestamp único para esta ejecución (se inicializa en main)
current_run_dir = ""  # Directorio del Run actual (Run_1, Run_2, etc.)

def _pids_posix_main():
    """PIDs de procesos main.py en POSIX vía pgrep ([] si pgrep no existe)."""
    try:
        result = subprocess.run(
            ["pgrep", "-f", "python.*main.py"],
            capture_output=True,
            text=True
        )
    except FileNotFoundError:
        return []  # pgrep no disponible: detección no fatal
    if result.returncode != 0:
        return []
    return result.stdout.strip().split('\n')


def _pids_windows_main():
    """PIDs de procesos main.py en Windows (psutil si está, tasklist si no)."""
    try:
        import psutil
        encontrados = []
        for proc in psutil.process_iter(['pid', 'cmdline']):
            try:
                cmdline = ' '.join(proc.info.get('cmdline') or [])
            except Exception:
                continue
            if 'main.py' in cmdline:
                encontrados.append(str(proc.info['pid']))
        return encontrados
    except ImportError:
        pass  # Sin psutil: aproximación con tasklist (procesos python.exe)
    result = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq python.exe", "/FO", "CSV", "/NH"],
        capture_output=True,
        text=True
    )
    if result.returncode != 0:
        return []
    pids = []
    for linea in result.stdout.strip().split('\n'):
        partes = [p.strip().strip('"') for p in linea.split('","')]
        if len(partes) >= 2 and partes[1].isdigit():
            pids.append(partes[1])
    return pids


def detectar_procesos_concurrentes():
    """
    Detecta si hay otros procesos de Plan Executor ejecutándose concurrentemente.
    Multiplataforma: pgrep en POSIX, psutil/tasklist en Windows.
    """
    try:
        # Buscar procesos que contengan main.py
        pids = _pids_windows_main() if is_windows() else _pids_posix_main()

        # Filtrar el propio proceso
        ajenos = other_pids(pids, os.getpid())

        if ajenos:
            print(f"{Fore.YELLOW}⚠️  ADVERTENCIA: Detectados {len(ajenos)} procesos concurrentes de Plan Executor{Style.RESET_ALL}")
            print(f"{Fore.YELLOW}   PIDs: {', '.join(ajenos)}{Style.RESET_ALL}")
            print(f"{Fore.CYAN}   💡 Esto puede causar interferencias. Considera finalizar otros procesos primero.{Style.RESET_ALL}")
            return len(ajenos)

        return 0

    except Exception as e:
        # Si falla la detección, no es crítico, solo continuar
        if debug_mode:
            print(f"{Fore.YELLOW}   🔍 No se pudo detectar procesos concurrentes: {e}{Style.RESET_ALL}")
        return 0

# Función para establecer el workspace globalmente (usado por la GUI)
def set_workspace(new_workspace):
    global workspace
    workspace = new_workspace

# Función para establecer el modo de ejecución
def set_interactive_mode(interactive):
    global interactive_mode
    interactive_mode = interactive

# Función para establecer el modo de ejecución automática
def set_auto_execute_mode(auto):
    global auto_execute_all
    auto_execute_all = auto

# Función para establecer el modo de confirmación gradual (por script)
def set_confirm_each_script_mode(confirm):
    global confirm_each_script
    confirm_each_script = confirm

def clean_ansi_colors(text):
    """Elimina códigos ANSI de color del texto"""
    ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
    return ansi_escape.sub('', text)

def extraer_variables(detalles):
    """Extrae y aplana variables definidas en un paso del plan YAML."""

    def aplanar_variables(data):
        """Convierte estructuras anidadas de variables en un dict plano."""
        resultado = {}

        if isinstance(data, dict):
            for k, v in data.items():
                if isinstance(v, (dict, list)):
                    # Si el valor es una estructura contenedora, buscar variables hijas.
                    resultado.update(aplanar_variables(v))
                else:
                    resultado[k] = v
        elif isinstance(data, list):
            for item in data:
                resultado.update(aplanar_variables(item))

        return resultado

    variables = {}
    for item in detalles:
        if 'Variables' in item:
            variables_data = item['Variables']
            variables.update(aplanar_variables(variables_data))

    return variables


def extraer_ejecuciones(detalles):
    """
    Detecta si las variables del paso están estructuradas como Ejecucion_N.
    En ese caso retorna una lista ordenada de dicts, uno por ejecución.

    Nota:
    - Si dentro de Ejecucion_N viene una lista con claves repetidas (por ejemplo,
      varias entradas "nombre_usuario"), se interpreta como múltiples ejecuciones.
    - Si las claves no se repiten, se mantiene el comportamiento anterior y se
      combinan en una sola ejecución.

    Si no hay patrón Ejecucion_N, retorna una lista con el único dict de variables
    planas (compatibilidad con pasos sin iteraciones múltiples).
    Retorna [{}] si no hay variables.
    """
    def expandir_valor_ejecucion(valor_ejecucion):
        """Expande el valor de Ejecucion_N a una lista de dicts de ejecución."""
        if isinstance(valor_ejecucion, dict):
            return [dict(valor_ejecucion)]

        if isinstance(valor_ejecucion, list):
            items_dict = [item for item in valor_ejecucion if isinstance(item, dict)]
            if not items_dict:
                return [{}]

            # Si hay claves repetidas entre items, cada item representa una ejecución.
            claves_vistas = set()
            hay_claves_repetidas = False
            for item in items_dict:
                for clave in item.keys():
                    if clave in claves_vistas:
                        hay_claves_repetidas = True
                        break
                    claves_vistas.add(clave)
                if hay_claves_repetidas:
                    break

            if hay_claves_repetidas:
                return [dict(item) for item in items_dict]

            combinado = {}
            for item in items_dict:
                combinado.update(item)
            return [combinado]

        return [{}]

    for item in detalles:
        if 'Variables' not in item:
            continue

        variables_data = item['Variables']
        raw_list = variables_data if isinstance(variables_data, list) else [variables_data]

        ejecuciones = []
        otras_variables = {}
        orden_interno = 0

        for entry in raw_list:
            if not isinstance(entry, dict):
                continue
            for k, v in entry.items():
                if re.match(r'^Ejecucion_\d+$', k):
                    numero_ejecucion = int(re.search(r'\d+$', k).group())
                    ejecuciones_expandida = expandir_valor_ejecucion(v)
                    for vars_ejecucion in ejecuciones_expandida:
                        ejecuciones.append((numero_ejecucion, orden_interno, vars_ejecucion))
                        orden_interno += 1
                else:
                    if not isinstance(v, (dict, list)):
                        otras_variables[k] = v

        if ejecuciones:
            ejecuciones_ordenadas = sorted(ejecuciones, key=lambda x: (x[0], x[1]))
            return [item[2] for item in ejecuciones_ordenadas]
        elif otras_variables:
            return [otras_variables]

    return [{}]

def normalizar_variables(variables_data):
    """Normaliza variables (dict o lista de dicts) a un diccionario."""
    variables = {}
    if isinstance(variables_data, list):
        for var_item in variables_data:
            if isinstance(var_item, dict):
                variables.update(var_item)
    elif isinstance(variables_data, dict):
        variables.update(variables_data)
    return variables

def reemplazar_placeholders_en_texto(texto, variables):
    """Reemplaza placeholders en formato {{ variable }} y {variable} dentro de un texto."""
    if not isinstance(texto, str) or not variables:
        return texto

    def _replace(match):
        nombre = match.group(1).strip()
        if nombre in variables:
            valor = variables[nombre]
            return "" if valor is None else str(valor)
        return match.group(0)

    texto = re.sub(r'\{\{\s*([^{}]+?)\s*\}\}', _replace, texto)
    return re.sub(r'(?<!\{)\{([^{}]+)\}(?!\})', _replace, texto)

def aplicar_variables_globales_en_estructura(data, variables):
    """Aplica variables globales a cualquier string dentro de la estructura YAML."""
    if not variables:
        return data

    if isinstance(data, dict):
        # Soporte para placeholder YAML sin comillas: {Variable}
        # PyYAML lo parsea como dict {'Variable': None}.
        if len(data) == 1:
            key_unico = next(iter(data.keys()))
            if data[key_unico] is None and key_unico in variables:
                valor = variables[key_unico]
                return "" if valor is None else valor

        return {k: aplicar_variables_globales_en_estructura(v, variables) for k, v in data.items()}
    elif isinstance(data, list):
        return [aplicar_variables_globales_en_estructura(item, variables) for item in data]
    elif isinstance(data, str):
        return reemplazar_placeholders_en_texto(data, variables)
    else:
        return data

def reemplazar_variables_en_archivo(archivo_path, variables):
    """Lee un archivo SQL, reemplaza las variables y retorna el contenido modificado"""
    if not variables:
        # Si no hay variables, leer y retornar el archivo tal como está
        try:
            with open(archivo_path, 'r', encoding='utf-8') as f:
                return f.read()
        except UnicodeDecodeError:
            # Intentar con otros encodings
            for encoding in ['utf-8-sig', 'latin1', 'cp1252']:
                try:
                    with open(archivo_path, 'r', encoding=encoding) as f:
                        return f.read()
                except UnicodeDecodeError:
                    continue
            raise Exception(f"No se pudo leer el archivo {archivo_path} con ningún encoding")
    
    # Leer el archivo
    contenido = None
    for encoding in ['utf-8', 'utf-8-sig', 'latin1', 'cp1252']:
        try:
            with open(archivo_path, 'r', encoding=encoding) as f:
                contenido = f.read()
            break
        except UnicodeDecodeError:
            continue
    
    if contenido is None:
        raise Exception(f"No se pudo leer el archivo {archivo_path} con ningún encoding")
    
    # Reemplazar variables en formato {{variable}}
    contenido_modificado = contenido
    for var_nombre, var_valor in variables.items():
        patron = f"{{{{{var_nombre}}}}}"
        contenido_modificado = contenido_modificado.replace(patron, str(var_valor))
        if debug_mode:
            print(f"DEBUG: Reemplazando {patron} con {var_valor}")

    return contenido_modificado

def mostrar_variables(variables, paso):
    """Muestra las variables y sus valores de forma organizada"""
    if not variables:
        return
    
    print(f"{Fore.BLUE}│{Style.RESET_ALL} {Fore.YELLOW}🔧 Variables definidas:{Style.RESET_ALL}")
    for var_nombre, var_valor in variables.items():
        # Truncar valores muy largos para la visualización
        valor_mostrar = str(var_valor)
        if len(valor_mostrar) > 60:
            valor_mostrar = valor_mostrar[:57] + "..."
        print(f"{Fore.BLUE}│{Style.RESET_ALL}    {Fore.CYAN}{var_nombre}:{Style.RESET_ALL} {valor_mostrar}")

def captured_print(*args, **kwargs):
    """Función print personalizada que captura la salida"""
    global console_output, capturing_output
    
    # Comportamiento normal de print
    print(*args, **kwargs)
    
    # Si estamos capturando, también guardar en la lista
    if capturing_output:
        # Convertir argumentos a string como lo hace print
        output = ' '.join(str(arg) for arg in args)
        if kwargs.get('end', '\n') == '\n':
            output += '\n'
        # Limpiar códigos ANSI para el reporte
        clean_output = clean_ansi_colors(output)
        console_output.append(clean_output)

# Función para establecer el modo debug
def set_debug_mode(debug):
    global debug_mode
    debug_mode = debug
    # Pasar el modo debug al módulo GenertateCSVv1_PRD
    GenertateCSVv1_PRD.DEBUG_MODE = debug

def leer_plan_yml(ruta_archivo):
    with open(ruta_archivo, 'r') as file:
        plan = yaml.safe_load(file)

    # Variables globales opcionales en cabecera del plan.
    # Si existen, se aplican a todo el contenido del YAML usando {variable}.
    if isinstance(plan, dict):
        variables_globales = normalizar_variables(plan.get('Variables', {}))
        if variables_globales:
            plan = aplicar_variables_globales_en_estructura(plan, variables_globales)

    return plan

def imprimir_detalles(plan):
    print("Detalles del YAML:")
    for clave, valor in plan.items():
        print(f"{clave}: {valor}")

def crear_carpeta_result():
    # Definir la ruta de la carpeta Result
    global current_run_dir
    carpeta_result = os.path.join(workspace, 'Result')
    
    # Verificar si la carpeta ya existe
    if not os.path.exists(carpeta_result):
        # Crear la carpeta
        os.makedirs(carpeta_result)
        print(f"Carpeta 'Result' creada en: {carpeta_result}")
    else:
        print(f"La carpeta 'Result' ya existe en: {carpeta_result}")
    
    # Detectar el siguiente número de Run disponible
    run_number = detectar_siguiente_run_number(carpeta_result)
    current_run_dir = os.path.join(carpeta_result, f'Run_{run_number}')
    
    # Crear la carpeta Run_X
    os.makedirs(current_run_dir, exist_ok=True)
    print(f"📁 Carpeta de ejecución creada: {os.path.relpath(current_run_dir, workspace)}")
    
    # Copiar Plan.yml a la carpeta Fuente dentro de Run_X
    plan_yml_path = os.path.join(workspace, 'Plan.yml')
    if os.path.exists(plan_yml_path):
        try:
            fuente_dir = os.path.join(current_run_dir, 'Fuente')
            os.makedirs(fuente_dir, exist_ok=True)
            plan_dest = os.path.join(fuente_dir, 'Plan.yml')
            shutil.copy2(plan_yml_path, plan_dest)
            print(f"{Fore.CYAN}📋 Plan.yml copiado a: {os.path.relpath(plan_dest, workspace)}{Style.RESET_ALL}")
        except Exception as e:
            print(f"{Fore.YELLOW}⚠️  No se pudo copiar Plan.yml: {str(e)}{Style.RESET_ALL}")
    
    return current_run_dir

def detectar_siguiente_run_number(result_dir):
    """
    Detecta el siguiente número de Run disponible en la carpeta Result.
    Si no hay corridas anteriores, retorna 1.
    Si hay Run_1, Run_2, etc., retorna el siguiente número secuencial.
    """
    if not os.path.exists(result_dir):
        return 1
    
    run_numbers = []
    for item in os.listdir(result_dir):
        item_path = os.path.join(result_dir, item)
        if os.path.isdir(item_path) and item.startswith('Run_'):
            try:
                # Extraer el número del directorio Run_X
                numero = int(item.replace('Run_', ''))
                run_numbers.append(numero)
            except ValueError:
                # Si no es un número válido, ignorar
                continue
    
    if not run_numbers:
        return 1
    
    # Retornar el siguiente número después del máximo
    return max(run_numbers) + 1

def get_consolidated_report_path(base_dir):
    """Retorna la ruta del reporte consolidado principal con timestamp"""
    global execution_timestamp, current_run_dir
    # Usar current_run_dir si está disponible, si no, usar base_dir
    report_dir = current_run_dir if current_run_dir else base_dir
    os.makedirs(report_dir, exist_ok=True)
    return os.path.join(report_dir, f"reporte_ejecucion_{execution_timestamp}.csv")

def get_step_report_path(base_dir, step_name):
    """Retorna la ruta del reporte específico del paso con timestamp"""
    global execution_timestamp, current_run_dir
    # Usar current_run_dir si está disponible, si no, usar base_dir
    report_dir = current_run_dir if current_run_dir else base_dir
    step_dir = os.path.join(report_dir, step_name)
    os.makedirs(step_dir, exist_ok=True)
    return os.path.join(step_dir, f"reporte_ejecucion_{execution_timestamp}.csv")

def write_to_consolidated_log(workspace, step_name, file_path, result):
    """Escribe al log consolidado principal (omite entradas simuladas)"""
    global current_run_dir
    # No escribir entradas simuladas al CSV
    if result == "Simulado":
        return
    
    # Usar current_run_dir si está disponible
    if not current_run_dir:
        result_dir = os.path.join(workspace, 'Result')
    else:
        result_dir = current_run_dir
    
    csv_path = get_consolidated_report_path(result_dir)
    file_exists = os.path.isfile(csv_path)
    with open(csv_path, mode='a', newline='') as file:
        writer = csv.writer(file)
        if not file_exists:
            writer.writerow(["Paso", "Archivo", "Resultado"])
        writer.writerow([step_name, file_path, result])

def write_to_step_log(workspace, step_name, file_path, result):
    """Escribe al log específico del paso (omite entradas simuladas)"""
    global current_run_dir
    # No escribir entradas simuladas al CSV
    if result == "Simulado":
        return
    
    # Usar current_run_dir si está disponible    
    if not current_run_dir:
        result_dir = os.path.join(workspace, 'Result')
    else:
        result_dir = current_run_dir
    
    csv_path = get_step_report_path(result_dir, step_name)
    file_exists = os.path.isfile(csv_path)
    with open(csv_path, mode='a', newline='') as file:
        writer = csv.writer(file)
        if not file_exists:
            writer.writerow(["Paso", "Archivo", "Resultado"])
        writer.writerow([step_name, file_path, result])

def limpiar_carpetas_vacias(result_dir):
    """Elimina carpetas vacías de manera recursiva en el directorio Result."""
    try:
        # Hacer múltiples pasadas para limpiar de abajo hacia arriba
        limpieza_realizada = True
        while limpieza_realizada and os.path.exists(result_dir):
            limpieza_realizada = False
            
            for root, dirs, files in os.walk(result_dir, topdown=False):
                # Procesar todos los directorios encontrados
                for dir_name in dirs:
                    dir_path = os.path.join(root, dir_name)
                    if os.path.exists(dir_path):
                        try:
                            # Eliminar si está completamente vacío
                            if not os.listdir(dir_path):
                                shutil.rmtree(dir_path)
                                limpieza_realizada = True
                        except (OSError, FileNotFoundError):
                            # Si no se puede eliminar, continuar
                            pass
    except Exception as e:
        pass  # Silenciosamente ignorar errores de limpieza

def generar_reporte_consolidado(result_dir):
    """
    Genera un reporte consolidado de todas las ejecuciones (Run_1, Run_2, etc.)
    en Result/Reporte_Ejecuciones.md con tabla de resultados
    """
    try:
        # Obtener lista de Run_X
        runs = []
        for item in sorted(os.listdir(result_dir)):
            item_path = os.path.join(result_dir, item)
            if os.path.isdir(item_path) and item.startswith('Run_'):
                try:
                    numero = int(item.replace('Run_', ''))
                    runs.append((numero, item, item_path))
                except ValueError:
                    continue
        
        if not runs:
            print(f"{Fore.YELLOW}⚠️  No se encontraron ejecuciones (Run_X) en {result_dir}{Style.RESET_ALL}")
            return None
        
        # Procesar cada Run
        reporte_data = []
        for numero, run_name, run_path in runs:
            # Buscar archivos de reporte markdown en el Run
            md_files = glob.glob(os.path.join(run_path, 'reporte_ejecucion_*.md'))
            
            resultado = "No identificado"
            scripts_totales = 0
            scripts_correctos = 0
            scripts_incorrectos = 0
            
            if md_files:
                # Usar el primer archivo de reporte encontrado
                md_file = md_files[0]
                
                try:
                    with open(md_file, 'r', encoding='utf-8') as f:
                        contenido = f.read()
                        
                        # Extraer información de ejecución del markdown
                        # Buscar línea "Scripts Ejecutados : X"
                        match_total = re.search(r'Scripts Ejecutados\s*:\s*(\d+)', contenido)
                        match_exitosos = re.search(r'Scripts Exitosos\s*:\s*(\d+)', contenido)
                        match_errores = re.search(r'Scripts Error\s*:\s*(\d+)', contenido)
                        
                        if match_total:
                            scripts_totales = int(match_total.group(1))
                        if match_exitosos:
                            scripts_correctos = int(match_exitosos.group(1))
                        if match_errores:
                            scripts_incorrectos = int(match_errores.group(1))
                        
                        # Determinar estado
                        if scripts_totales == 0:
                            resultado = "Vacío"
                        elif scripts_incorrectos == 0:
                            resultado = "Correcto" if scripts_correctos > 0 else "Vacío"
                        else:
                            resultado = "Parcial" if scripts_correctos > 0 else "Error"
                
                except Exception as e:
                    resultado = "Error leyendo"
                    if debug_mode:
                        print(f"{Fore.YELLOW}DEBUG: Error procesando {md_file}: {e}{Style.RESET_ALL}")
            else:
                # Si no hay archivo de reporte, verificar si la carpeta tiene contenido
                contenido_carpeta = os.listdir(run_path)
                if not contenido_carpeta:
                    resultado = "Carpeta vacía"
                else:
                    resultado = "Sin reporte"
                    scripts_totales = len([f for f in contenido_carpeta if f.endswith('.csv')])
            
            reporte_data.append({
                'run': run_name,
                'resultado': resultado,
                'total': scripts_totales,
                'correctos': scripts_correctos,
                'incorrectos': scripts_incorrectos
            })
        
        # Generar archivo markdown con reporte consolidado
        reporte_path = os.path.join(result_dir, 'Reporte_Ejecuciones.md')
        
        with open(reporte_path, 'w', encoding='utf-8') as f:
            f.write("# 📊 Plan Executor 2.0 - Reporte Consolidado de Ejecuciones\n\n")
            f.write(f"**Generado:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  \n")
            f.write(f"**Directorio:** Result/  \n\n")
            
            f.write("## 📈 Resumen de Ejecuciones\n\n")
            
            # Estadísticas totales
            total_runs = len(reporte_data)
            correctos = sum(1 for r in reporte_data if r['resultado'] == 'Correcto')
            parciales = sum(1 for r in reporte_data if r['resultado'] == 'Parcial')
            errores = sum(1 for r in reporte_data if r['resultado'] == 'Error')
            vacios = sum(1 for r in reporte_data if r['resultado'] == 'Carpeta vacía')
            
            f.write(f"- **Total de ejecuciones:** {total_runs}\n")
            f.write(f"- **Correctas:** {correctos} ✅\n")
            f.write(f"- **Parciales:** {parciales} ⚠️\n")
            f.write(f"- **Con errores:** {errores} ❌\n")
            f.write(f"- **Carpetas vacías:** {vacios} 🗑️\n\n")
            
            f.write("## 📋 Tabla de Ejecuciones\n\n")
            f.write("| Ejecución | Resultado | Scripts Total | Scripts Correctos | Scripts Incorrectos |\n")
            f.write("|-----------|-----------|---------------|-------------------|---------------------|\n")
            
            for data in reporte_data:
                resultado_icon = "✅" if data['resultado'] == 'Correcto' else "⚠️" if data['resultado'] == 'Parcial' else "❌" if data['resultado'] == 'Error' else "🗑️" if data['resultado'] == 'Carpeta vacía' else "ⓘ"
                f.write(f"| {data['run']} | {resultado_icon} {data['resultado']} | {data['total']} | {data['correctos']} | {data['incorrectos']} |\n")
            
            f.write(f"\n---\n*Reporte generado automáticamente por Plan Executor 2.0*\n")
        
        print(f"{Fore.GREEN}✅ Reporte consolidado generado: {os.path.relpath(reporte_path, result_dir)}{Style.RESET_ALL}")
        return reporte_path
    
    except Exception as e:
        print(f"{Fore.RED}❌ Error generando reporte consolidado: {e}{Style.RESET_ALL}")
        return None

def handle_signal(signum, frame):
    """Maneja la señal SIGINT (Ctrl+C) para limpiar carpetas vacías antes de salir"""
    global current_run_dir, workspace
    
    print()
    print(f"{Fore.YELLOW}⏸️  Interrupción detectada (Ctrl+C){Style.RESET_ALL}")
    
    # Limpiar la carpeta actual si está vacía (ignorando Plan.yml)
    if current_run_dir and os.path.exists(current_run_dir):
        try:
            contenido = os.listdir(current_run_dir)
            contenido_sin_plan = [f for f in contenido if f != 'Plan.yml']
            
            # Eliminar si está vacía o solo contiene Plan.yml
            if not contenido_sin_plan:
                shutil.rmtree(current_run_dir)
                print(f"{Fore.YELLOW}🗑️  Carpeta vacía eliminada: {os.path.relpath(current_run_dir)}{Style.RESET_ALL}")
        except Exception as e:
            if debug_mode:
                print(f"{Fore.YELLOW}DEBUG: No se pudo eliminar carpeta: {e}{Style.RESET_ALL}")
    
    # Limpiar todas las carpetas vacías en Result
    if workspace:
        try:
            result_dir = os.path.join(workspace, 'Result')
            if os.path.exists(result_dir):
                limpiar_carpetas_vacias(result_dir)
        except Exception as e:
            if debug_mode:
                print(f"{Fore.YELLOW}DEBUG: Error limpiando carpetas: {e}{Style.RESET_ALL}")
    
    print(f"{Fore.RED}❌ Programa finalizado por el usuario{Style.RESET_ALL}")
    sys.exit(0)

def generate_markdown_report(workspace, plan, execution_details, results, captured_console_output, elapsed_time=0):
    """Genera un reporte en formato Markdown con los mensajes de consola capturados"""
    global execution_timestamp, current_run_dir
    result_dir = current_run_dir if current_run_dir else os.path.join(workspace, 'Result')
    md_path = os.path.join(result_dir, f"reporte_ejecucion_{execution_timestamp}.md")
    
    # Calcular estadísticas
    real_results = [(s, f, r) for s, f, r in results if r != "Simulado"]
    total = len(real_results)
    exitosos = sum(1 for _, _, r in real_results if r == "Correcta")
    errores = total - exitosos
    status_icon = "✅" if errores == 0 else "❌"
    mins, secs = divmod(elapsed_time, 60)
    secs_str = f"{secs:.1f}" if mins > 0 else f"{secs:.1f}"
    tiempo_str = f"{int(mins)}m {secs_str}s" if mins > 0 else f"{secs_str} segundos"
    
    with open(md_path, 'w', encoding='utf-8') as file:
        # Encabezado principal
        file.write("# 🚀 Plan Executor 2.0 - Reporte de Ejecución\n\n")
        file.write(f"**TK:** {plan['TK']}  \n")
        file.write(f"**Workspace:** {workspace}  \n\n")
        
        # Sección 1: Resumen de ejecución
        file.write(f"## 📺 Salida de Ejecución :  {status_icon} \n")
        file.write(f"Scripts Ejecutados : {total}  \n")
        file.write(f"Scripts Exitosos   : {exitosos}  \n")
        file.write(f"Scripts Error      : {errores}  \n\n")
        file.write(f"Tiempo de ejecución: {tiempo_str}\n\n")
        
        # Sección 2: Tabla de resultados (filtrar entradas simuladas)
        file.write("## 📊 Tabla de Resultados\n\n")
        file.write("| Paso | Archivo | Resultado |\n")
        file.write("|------|---------|----------|\n")
        for step, file_path, result in real_results:
            file.write(f"| {step} | {file_path} | {result} |\n")
        file.write("\n")
        
        # Sección 3: Detalle completo de consola
        file.write("## 📺 Detalle de Ejecución\n\n")
        file.write("```\n")
        for line in captured_console_output:
            file.write(line)
        file.write("```\n\n")
        
        # Resumen final
        file.write("## 📋 Resumen Final\n\n")
        archivos_generados = []
        run_relpath = os.path.relpath(result_dir, os.path.join(workspace, 'Result'))
        archivos_generados.append(f"📄 `{run_relpath}/reporte_ejecucion_{execution_timestamp}.csv` - Reporte consolidado de ejecución")
        archivos_generados.append(f"📄 `{run_relpath}/reporte_ejecucion_{execution_timestamp}.md` - Reporte detallado en formato Markdown")
        for step, _, _ in real_results:
            entry = f"📁 `{run_relpath}/{step}/` - Carpeta con resultados específicos del paso"
            if entry not in archivos_generados:
                archivos_generados.append(entry)
        file.write("### Archivos generados:\n\n")
        for archivo in archivos_generados:
            file.write(f"- {archivo}\n")
        file.write(f"\n---\n*Reporte generado automáticamente por Plan Executor 2.0*\n")
    
    print(f"📝 Reporte Markdown generado: {md_path}")
    return md_path

def detectar_ambiente(servidor):
    """Detecta el ambiente basado en la terminación del servidor"""
    if not servidor:
        return "NO_IDENTIFICADO"
    
    # Obtener solo la primera parte del servidor (antes del primer punto)
    servidor_base = servidor.split('.')[0].lower().strip()
    
    # Buscar patrón pXX, cXX, dXX al final del nombre base
    if len(servidor_base) >= 3:
        ultimos_3 = servidor_base[-3:]
        
        if ultimos_3.startswith('p') and ultimos_3[1:].isdigit():
            return "PRODUCCION"
        elif ultimos_3.startswith('c') and ultimos_3[1:].isdigit():
            return "CERTIFICACION"
        elif ultimos_3.startswith('d') and ultimos_3[1:].isdigit():
            return "DESARROLLO"
    
    # Si no encuentra patrón exacto con 3 caracteres, buscar p, c, d seguido de números
    import re
    match = re.search(r'([pcd])(\d+)$', servidor_base)
    if match:
        letra = match.group(1)
        if letra == 'p':
            return "PRODUCCION"
        elif letra == 'c':
            return "CERTIFICACION"
        elif letra == 'd':
            return "DESARROLLO"
    
    return "NO_IDENTIFICADO"

def simular_ejecutar_script(servidor, base_datos, ruta, archivo, tipo, sub_tipo, max_length=50):
    #print(f"Ejecutando en servidor {servidor}, base de datos {base_datos}, ruta {ruta}, archivo {archivo}, tipo {tipo}, subtipo {sub_tipo}")
    #print("Simulación omitida. No se simula desde el 20250609")
    return  # Ya no se simula 20250609

    # validar si existe el archivo en la ruta
    if not os.path.exists(archivo):
        #print(f"- {archivo} no encontrado")
        estado = f"{Fore.RED}no encontrado{Style.RESET_ALL}"
    else:
        #print(f"- {archivo} encontrado")
        estado = f"{Fore.GREEN}encontrado{Style.RESET_ALL}"
    print(f"- {archivo.ljust(max_length)} {estado}")
    # validar si existe el archivo en la ruta   
    # if not os.path.exists(ruta + "/" + archivo):
    #     print(f"Archivo {archivo} no encontrado")

def ejecutar_script(servidor, base_datos, ruta, archivo, tipo, sub_tipo, result_dir, extension=None, variables=None,
                     capturar_plan=False, capturar_estadisticas=False):
    archivo_nombre = os.path.basename(archivo)
    servidor_corto = servidor.split('.')[0] if '.' in servidor else servidor
    base_datos_corta = base_datos.split('.')[-1] if '.' in base_datos else base_datos
    
    # Obtener información de la subcarpeta
    archivo_relativo = os.path.relpath(archivo, ruta)
    directorio_archivo = os.path.dirname(archivo_relativo)
    
    # Mostrar subtítulo del script de forma simple
    if directorio_archivo and directorio_archivo != '.':
        script_info = f"({directorio_archivo}/) {archivo_nombre}"
    else:
        script_info = archivo_nombre
    
    captured_print(f"{Fore.BLUE}    SCRIPT: {script_info} {Fore.BLUE}{'─'*50}{Style.RESET_ALL}")

    split_semicolon = True if tipo == 'multiquery' else False
    
    # *** MANEJO DE VARIABLES ***
    sql_file = archivo
    archivo_temporal = None
    
    # Si hay variables, crear archivo temporal con las variables reemplazadas
    if variables:
        try:
            contenido_modificado = reemplazar_variables_en_archivo(archivo, variables)
            
            # Crear archivo temporal en el directorio result_dir
            os.makedirs(result_dir, exist_ok=True)
            
            # Crear archivo temporal con mismo nombre pero en directorio result
            temp_file_path = os.path.join(result_dir, f"temp_{archivo_nombre}")
            
            with open(temp_file_path, 'w', encoding='utf-8') as temp_file:
                temp_file.write(contenido_modificado)
            
            sql_file = temp_file_path
            archivo_temporal = temp_file_path
            
            if debug_mode:
                captured_print(f"{Fore.CYAN}    DEBUG: Archivo temporal creado con variables reemplazadas: {temp_file_path}")
        
        except Exception as e:
            captured_print(f"{Fore.RED}    ERROR: No se pudieron reemplazar las variables: {str(e)}")
            # Continuar con archivo original si hay error
            sql_file = archivo
    
    # Mapear el subtipo del Plan.yml al parámetro tipo_query_select
    if sub_tipo == 'select':
        tipo_query_select = "true"
    elif sub_tipo == 'noSelect':
        tipo_query_select = "false"
    elif sub_tipo == 'definition':
        tipo_query_select = "definition"
    elif sub_tipo == 'multiselect':
        tipo_query_select = "multiselect"
    elif sub_tipo == 'auto':
        tipo_query_select = "auto"
    else:
        # Por defecto, usar detección automática para valores desconocidos
        tipo_query_select = "auto"
    
    server = servidor
    database = base_datos
    
    # Capturar información para el reporte
    execution_info = {
        'archivo': script_info,
        'split_semicolon': split_semicolon,
        'tipo_query': tipo_query_select,
        'servidor': servidor_corto,
        'base_datos': base_datos_corta,
        'log_messages': [],
        'resultados': []
    }
    
    try:
        # Configurar la captura de salida en GenertateCSVv1_PRD
        import GenertateCSVv1_PRD
        GenertateCSVv1_PRD.set_capture_output(console_output, capturing_output)
        
        output = sql_execute(server, database, sql_file, split_semicolon, tipo_query_select, result_dir, extension)
        
        # *** ANÁLISIS DE OPTIMIZACIÓN (opcional, aislado de la ejecución real) ***
        # Solo se activa si el paso define 'plan: si' y/o 'estadisticas: si' en Plan.yml.
        # No afecta ni modifica la ejecución anterior; usa su propia conexión.
        if capturar_plan or capturar_estadisticas:
            try:
                GenertateCSVv1_PRD.capturar_plan_estadisticas(
                    server, database, sql_file, result_dir, split_semicolon,
                    capturar_plan=capturar_plan,
                    capturar_estadisticas=capturar_estadisticas,
                    tipo_detectado=sub_tipo
                )
            except Exception as e:
                captured_print(f"{Fore.YELLOW}    ⚠️  No se pudo capturar plan/estadísticas: {str(e)}{Style.RESET_ALL}")
        
        # Limpiar archivo temporal si fue creado
        if archivo_temporal and os.path.exists(archivo_temporal):
            try:
                os.remove(archivo_temporal)
                if debug_mode:
                    captured_print(f"{Fore.CYAN}    DEBUG: Archivo temporal eliminado: {archivo_temporal}")
            except Exception as e:
                if debug_mode:
                    captured_print(f"{Fore.YELLOW}    DEBUG: No se pudo eliminar archivo temporal: {str(e)}")
        
        # Mostrar resultado de forma simple
        if output == 0:
            captured_print(f"        {Fore.GREEN}✅ Exitoso{Style.RESET_ALL}")
            resultado_texto = "Correcta"
            execution_info['estado'] = "Exitoso"
        elif output == 1:
            captured_print(f"        {Fore.YELLOW}⚠️  Parcial{Style.RESET_ALL}")
            resultado_texto = "Incorrecta, con algunas correctas"
            execution_info['estado'] = "Parcial"
        else:
            captured_print(f"        {Fore.RED}❌ Fallido{Style.RESET_ALL}")
            resultado_texto = "Incorrecta"
            execution_info['estado'] = "Fallido"
        
        return resultado_texto, execution_info
        
    except Exception as e:
        # Limpiar archivo temporal en caso de error
        if archivo_temporal and os.path.exists(archivo_temporal):
            try:
                os.remove(archivo_temporal)
                if debug_mode:
                    captured_print(f"{Fore.CYAN}    DEBUG: Archivo temporal eliminado tras error: {archivo_temporal}")
            except:
                pass  # Ignorar errores al limpiar
                
        captured_print(f"        {Fore.RED}❌ Error: {str(e)}{Style.RESET_ALL}")
        execution_info['estado'] = "Error"
        execution_info['error'] = str(e)
        return "Incorrecta", execution_info

def procesar_paso(paso, detalles, simular=False):
    global execution_details, confirm_each_script  # Acceder a variables globales
    
    # Mostrar título grande del paso
    captured_print(f"\n{Fore.MAGENTA}{Style.BRIGHT}{'='*80}{Style.RESET_ALL}")
    captured_print(f"{Fore.MAGENTA}{Style.BRIGHT}🚀 {paso.upper()} {Fore.MAGENTA}{'─'*50}{Style.RESET_ALL}")
    captured_print(f"{Fore.MAGENTA}{'='*80}{Style.RESET_ALL}\n")
    
    tipo = next(item['Tipo'] for item in detalles if 'Tipo' in item)
    
    # Para compatibilidad: buscar primero SubtipoQuery (nueva estructura) y luego Subtipo (estructura anterior)
    sub_tipo = next((item['SubtipoQuery'] for item in detalles if 'SubtipoQuery' in item), 
                    next((item['Subtipo'] for item in detalles if 'Subtipo' in item), None))
    
    # Para SQL: obtener TipoQuery si existe (nueva estructura) o usar Tipo si es la estructura anterior
    tipo_query = None
    if tipo == 'sql':
        tipo_query = next((item['TipoQuery'] for item in detalles if 'TipoQuery' in item), None)
        # Compatibilidad con estructura anterior: mapear algunos valores de Tipo a TipoQuery
        if not tipo_query and sub_tipo:
            # Si no hay TipoQuery pero tenemos subtipo, asumir simplequery por defecto
            tipo_query = 'simplequery'
    elif tipo in ['simplequery', 'multiquery']:  # Compatibilidad con estructura anterior
        tipo_query = tipo
        tipo = 'sql'  # Convertir a la nueva estructura

    if tipo == 'python':
        # ...existing code...
        # Verificar si se debe ejecutar este paso
        ejecutar = next((item['Ejecutar'] for item in detalles if 'Ejecutar' in item), "si")
        
        # Manejar tanto valores booleanos como strings para la propiedad Ejecutar
        if (isinstance(ejecutar, bool) and not ejecutar) or str(ejecutar).upper() in ['NO', 'FALSE', 'N']:
            captured_print(f"{Fore.YELLOW}⏭️  Paso omitido{Style.RESET_ALL}")
            return []
        
        # Crear carpeta OUT si no existe para scripts Python (en el directorio actual)
        carpeta_out = 'OUT'
        if not os.path.exists(carpeta_out):
            os.makedirs(carpeta_out)
            captured_print(f"{Fore.CYAN}📁 Carpeta 'OUT' creada en: {os.path.abspath(carpeta_out)}{Style.RESET_ALL}")
            
        script_path = next(item['Script'] for item in detalles if 'Script' in item)
        argumentos = next(item['Argumentos'] for item in detalles if 'Argumentos' in item)
        #argumentos = next((item.get('Argumentos', '') for item in detalles if 'Script' in item), '')
        #script_path = os.path.join(workspace, script) if not os.path.isabs(script) else script
        argumentos = argumentos.replace("{workspace}", workspace)
        
        # Mostrar información del script Python de forma simple
        script_nombre = os.path.basename(script_path)
        captured_print(f"{Fore.BLUE}    SCRIPT PYTHON: {script_nombre} {Fore.BLUE}{'─'*40}{Style.RESET_ALL}")
        if argumentos:
            captured_print(f"    Argumentos: {argumentos}")
        
        if not simular:
            if not confirmar_ejecucion():
                captured_print(f"{Fore.YELLOW}⏭️  Paso omitido por el usuario{Style.RESET_ALL}")
                return []
            
            captured_print(f"{Fore.YELLOW}⏳ Iniciando ejecución del script...{Style.RESET_ALL}")
            
            try:
                comando_py = build_python_command(script_path, argumentos)
                result = subprocess.run(comando_py)
                
                # Mostrar resultado simple
                if result.returncode == 0:
                    captured_print(f"        {Fore.GREEN}✅ Exitoso{Style.RESET_ALL}")
                    estado = "Correcta"
                else:
                    captured_print(f"        {Fore.RED}❌ Error (código {result.returncode}){Style.RESET_ALL}")
                    estado = f"Incorrecta (code {result.returncode})"
                
            except Exception as e:
                captured_print(f"        {Fore.RED}❌ Error: {str(e)}{Style.RESET_ALL}")
                estado = "Incorrecta"
            
            # Guardar resultado en ambos logs
            write_to_consolidated_log(workspace, paso, script_path, estado)
            write_to_step_log(workspace, paso, script_path, estado)
            return [(paso, script_path, estado)]
        else:
            print(f"    {Fore.MAGENTA}📜 Script Python: {script_nombre}{Style.RESET_ALL}")
            return [(paso, script_path, "Simulado")]
            
    elif tipo == 'shell':
        # Verificar si se debe ejecutar este paso
        ejecutar = next((item['Ejecutar'] for item in detalles if 'Ejecutar' in item), "si")
        
        # Manejar tanto valores booleanos como strings para la propiedad Ejecutar
        if (isinstance(ejecutar, bool) and not ejecutar) or str(ejecutar).upper() in ['NO', 'FALSE', 'N']:
            captured_print(f"{Fore.YELLOW}⏭️  Paso omitido{Style.RESET_ALL}")
            return []
            
        script_path = next(item['Script'] for item in detalles if 'Script' in item)
        argumentos = next((item['Argumentos'] for item in detalles if 'Argumentos' in item), "")
        shell_type = next((item['Shell'] for item in detalles if 'Shell' in item), "bash")  # bash por defecto
        
        # Resolver ruta relativa si es necesario
        if not os.path.isabs(script_path):
            script_path = os.path.join(workspace, script_path)
            
        # Sustituir {workspace} en argumentos
        argumentos = argumentos.replace("{workspace}", workspace)
        
        # Crear carpeta específica para este paso dentro del Run actual
        result_dir = os.path.join(current_run_dir, paso)
        os.makedirs(result_dir, exist_ok=True)
        
        # Copiar script a la carpeta Result del paso
        script_nombre = os.path.basename(script_path)
        script_dest = os.path.join(result_dir, script_nombre)
        
        # Mostrar información del script Shell de forma simple
        captured_print(f"{Fore.BLUE}    SCRIPT SHELL ({shell_type.upper()}): {script_nombre} {Fore.BLUE}{'─'*40}{Style.RESET_ALL}")
        if argumentos:
            captured_print(f"    Argumentos: {argumentos}")
        
        if not simular:
            if not confirmar_ejecucion():
                captured_print(f"{Fore.YELLOW}⏭️  Paso omitido por el usuario{Style.RESET_ALL}")
                return []
            
            captured_print(f"{Fore.YELLOW}⏳ Iniciando ejecución del script shell...{Style.RESET_ALL}")
            
            try:
                # Copiar el script al directorio de resultado del paso
                shutil.copy2(script_path, script_dest)
                
                # Hacer el script ejecutable (solo POSIX; en Windows no aplica)
                if os.name != 'nt':
                    try:
                        os.chmod(script_dest, 0o755)
                    except OSError:
                        pass

                # Construir el comando según el tipo de shell usando ruta absoluta
                # (lista portable: powershell/pwsh/cmd en Windows, bash/zsh/sh en POSIX)
                script_abs_path = os.path.abspath(script_dest)
                comando_argv = build_shell_command(shell_type, script_abs_path, argumentos)
                comando = format_command_for_log(comando_argv)
                
                # Generar archivo de log
                script_base_name = os.path.splitext(script_nombre)[0]
                log_file_path = os.path.join(result_dir, f"{script_base_name}.log")
                
                # Escribir inicio del log
                with open(log_file_path, 'w', encoding='utf-8') as log_file:
                    log_file.write(f"╔══════════════════════════════════════════════════════════════════════════════════╗\n")
                    log_file.write(f"║                           SHELL SCRIPT EXECUTION LOG                             ║\n")
                    log_file.write(f"╠══════════════════════════════════════════════════════════════════════════════════╣\n")
                    log_file.write(f"║ 📋 Script: {script_nombre:<67} ║\n")
                    log_file.write(f"║ 🕐 Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S'):<63} ║\n")
                    log_file.write(f"║ 💻 Comando: {comando[:65]:<65} ║\n")
                    if len(comando) > 65:
                        log_file.write(f"║         {comando[65:]:<72} ║\n")
                    log_file.write(f"╚══════════════════════════════════════════════════════════════════════════════════╝\n\n")
                
                result = subprocess.run(
                    comando_argv,
                    cwd=workspace,  # Ejecutar desde el workspace
                    capture_output=True,
                    text=True
                )
                
                # Escribir resultados en el log
                with open(log_file_path, 'a', encoding='utf-8') as log_file:
                    log_file.write("🔍 RESULTADO DE EJECUCIÓN\n")
                    log_file.write("═" * 80 + "\n\n")
                    
                    if result.stdout:
                        log_file.write("📤 SALIDA ESTÁNDAR (STDOUT):\n")
                        log_file.write("-" * 40 + "\n")
                        log_file.write(result.stdout + "\n\n")
                    
                    if result.stderr:
                        log_file.write("⚠️ ERRORES (STDERR):\n")
                        log_file.write("-" * 40 + "\n")
                        log_file.write(result.stderr + "\n\n")
                    
                    log_file.write(f"🏁 CÓDIGO DE SALIDA: {result.returncode}\n")
                    if result.returncode == 0:
                        log_file.write("✅ ESTADO: EXITOSO\n")
                    else:
                        log_file.write(f"❌ ESTADO: ERROR (código {result.returncode})\n")
                    
                    log_file.write("\n" + "═" * 80 + "\n")
                    log_file.write(f"🕐 Finalizado: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                
                # Mostrar salida del comando
                if result.stdout:
                    captured_print(f"📤 Salida:\n{result.stdout}")
                if result.stderr:
                    captured_print(f"⚠️ Errores:\n{result.stderr}")
                
                # Mostrar resultado
                if result.returncode == 0:
                    captured_print(f"        {Fore.GREEN}✅ Exitoso{Style.RESET_ALL}")
                    estado = "Correcta"
                else:
                    captured_print(f"        {Fore.RED}❌ Error (código {result.returncode}){Style.RESET_ALL}")
                    estado = f"Incorrecta (code {result.returncode})"
                
                # Informar sobre el log generado
                captured_print(f"        {Fore.CYAN}📝 Log generado: {os.path.relpath(log_file_path, workspace)}{Style.RESET_ALL}")
                
            except Exception as e:
                captured_print(f"        {Fore.RED}❌ Error: {str(e)}{Style.RESET_ALL}")
                estado = "Incorrecta"
                
                # Generar log de error si es posible
                try:
                    script_base_name = os.path.splitext(script_nombre)[0]
                    log_file_path = os.path.join(result_dir, f"{script_base_name}.log")
                    
                    with open(log_file_path, 'w', encoding='utf-8') as log_file:
                        log_file.write(f"╔══════════════════════════════════════════════════════════════════════════════════╗\n")
                        log_file.write(f"║                           SHELL SCRIPT EXECUTION LOG                             ║\n")
                        log_file.write(f"╠══════════════════════════════════════════════════════════════════════════════════╣\n")
                        log_file.write(f"║ 📋 Script: {script_nombre:<67} ║\n")
                        log_file.write(f"║ 🕐 Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S'):<63} ║\n")
                        log_file.write(f"║ ❌ ERROR EN EJECUCIÓN: {str(e)[:54]:<54} ║\n")
                        log_file.write(f"╚══════════════════════════════════════════════════════════════════════════════════╝\n\n")
                        
                        log_file.write("❌ ERROR DE EXCEPCIÓN:\n")
                        log_file.write("-" * 40 + "\n")
                        log_file.write(f"{str(e)}\n\n")
                        log_file.write(f"🕐 Finalizado: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                    
                    captured_print(f"        {Fore.CYAN}📝 Log de error generado: {os.path.relpath(log_file_path, workspace)}{Style.RESET_ALL}")
                except:
                    pass  # Si no se puede generar el log, continuar sin él
            
            # Guardar resultado en ambos logs
            write_to_consolidated_log(workspace, paso, script_dest, estado)
            write_to_step_log(workspace, paso, script_dest, estado)
            return [(paso, script_dest, estado)]
        else:
            captured_print(f"    {Fore.MAGENTA}📜 Script Shell ({shell_type}): {script_nombre}{Style.RESET_ALL}")
            return [(paso, script_path, "Simulado")]
    else:
        ejecutar = next((item['Ejecutar'] for item in detalles if 'Ejecutar' in item), "si")
        servidor = next(item['Servidor'] for item in detalles if 'Servidor' in item)
        base_datos = next(item['BaseDatos'] for item in detalles if 'BaseDatos' in item)
        auxRuta = next(item['Ruta'] for item in detalles if 'Ruta' in item)
        archivos = next(item['Archivos'] for item in detalles if 'Archivos' in item)
        extension = next((item['Extension'] for item in detalles if 'Extension' in item), None)

        # *** OPCIONAL: captura de plan de ejecución y estadísticas para optimización ***
        # No cambia la ejecución normal del paso; solo agrega archivos adicionales si se pide.
        def _es_afirmativo(valor):
            if isinstance(valor, bool):
                return valor
            return str(valor).strip().upper() in ['SI', 'SÍ', 'TRUE', 'YES', '1']

        capturar_plan = _es_afirmativo(next((item['plan'] for item in detalles if 'plan' in item), "no"))
        capturar_estadisticas = _es_afirmativo(next((item['estadisticas'] for item in detalles if 'estadisticas' in item), "no"))
        
        # *** EXTRAER EJECUCIONES DEL PASO (soporta Ejecucion_N múltiples) ***
        ejecuciones = extraer_ejecuciones(detalles)
        variables = ejecuciones[0] if ejecuciones else {}  # compatibilidad legado
        if debug_mode:
            captured_print(f"{Fore.CYAN}DEBUG: Ejecuciones extraídas del paso {paso}: {len(ejecuciones)} set(s)")

        ruta = workspace if auxRuta in [".", ""] else os.path.join(workspace, auxRuta)

        # Manejar tanto valores booleanos como strings para la propiedad Ejecutar
        if (isinstance(ejecutar, bool) and not ejecutar) or str(ejecutar).upper() in ['NO', 'FALSE', 'N']:
            captured_print(f"{Fore.YELLOW}⏭️  Paso omitido{Style.RESET_ALL}")
            return []

        # Preparar archivos para mostrar
        if archivos == 'All':
            # Buscar todos los archivos SQL en la ruta
            archivos = sorted([os.path.join(root, f) for root, _, files in os.walk(ruta) for f in files if f.endswith('.sql')])
        else:
            archivos = [os.path.join(ruta, archivo) for archivo in archivos]
        
        # Mostrar información básica del paso
        servidor_corto = servidor.split('.')[0] if '.' in servidor else servidor
        base_datos_corta = base_datos.split('.')[-1] if '.' in base_datos else base_datos
        ambiente = detectar_ambiente(servidor)
        
        # Almacenar detalles para el reporte Markdown
        execution_details[paso] = {
            'servidor': servidor,
            'base_datos': base_datos,
            'tipo': tipo,
            'tipo_query': tipo_query,
            'subtipo': sub_tipo,
            'archivos_count': len(archivos),
            'ambiente': ambiente,
            'archivos_ejecutados': [],  # Lista para detalles de cada archivo ejecutado
            'logs_ejecucion': []  # Lista para logs de ejecución
        }
        
        deteccion_info = ""
        if sub_tipo == 'auto':
            # Para detección automática, analizar el contenido completo de todos los archivos
            contenido_completo = ""
            tipos_detectados = {}
            
            # Si hay múltiples archivos SQL, concatenar todo el contenido
            for archivo in archivos:
                try:
                    # Intentar diferentes encodings
                    contenido_archivo = None
                    for encoding in ['utf-8', 'utf-8-sig', 'latin1', 'cp1252']:
                        try:
                            with open(archivo, 'r', encoding=encoding) as f:
                                contenido_archivo = f.read()
                            break
                        except UnicodeDecodeError:
                            continue
                    
                    if contenido_archivo is not None:
                        contenido_completo += "\n" + contenido_archivo
                    else:
                        tipos_detectados['encoding_error'] = tipos_detectados.get('encoding_error', 0) + 1
                except Exception as e:
                    tipos_detectados['read_error'] = tipos_detectados.get('read_error', 0) + 1
            
            # Analizar TODO el contenido junto para detectar tipos mixtos
            if contenido_completo.strip():
                tipo_detectado_global = auto_detect_query_type(contenido_completo)
                
                # DEBUG: Agregar logging para diagnóstico
                if debug_mode:
                    print(f"DEBUG: Contenido leído: {len(contenido_completo)} caracteres")
                    print(f"DEBUG: Tipo detectado global: {tipo_detectado_global}")
                
                # Crear resumen de detección basado en el análisis global
                if tipo_detectado_global == 'mix':
                    deteccion_info = f" {Fore.CYAN}(detectado: script mix - SELECT + control/DML){Style.RESET_ALL}"
                elif tipo_detectado_global == 'multiselect':
                    deteccion_info = f" {Fore.CYAN}(detectado: múltiples SELECT){Style.RESET_ALL}"
                elif tipo_detectado_global == 'select':
                    deteccion_info = f" {Fore.CYAN}(detectado: SELECT){Style.RESET_ALL}"
                elif tipo_detectado_global == 'non_select':
                    deteccion_info = f" {Fore.CYAN}(detectado: script sin resultado - control/DML){Style.RESET_ALL}"
                elif tipo_detectado_global == 'definition':
                    deteccion_info = f" {Fore.CYAN}(detectado: consulta de definición){Style.RESET_ALL}"
                else:
                    deteccion_info = f" {Fore.CYAN}(detectado: {tipo_detectado_global}){Style.RESET_ALL}"
            else:
                # Si hay errores de lectura, mostrar información de errores
                if tipos_detectados:
                    resumen_errores = []
                    for tipo_error, count in tipos_detectados.items():
                        resumen_errores.append(f"{count} {tipo_error}")
                    deteccion_info = f" {Fore.RED}(errores: {', '.join(resumen_errores)}){Style.RESET_ALL}"
                else:
                    deteccion_info = f" {Fore.CYAN}(auto){Style.RESET_ALL}"
        elif sub_tipo in ['select', 'noSelect', 'definition', 'multiselect', 'mix']:
            deteccion_info = f" {Fore.YELLOW}(manual){Style.RESET_ALL}"
        
        captured_print(f"📊 Servidor: {servidor_corto} | Base: {base_datos_corta} | Ambiente: {ambiente} | Tipo: {tipo} | TipoQuery: {tipo_query or 'N/A'} | Subtipo: {sub_tipo}{deteccion_info}")
        captured_print(f"📄 Archivos encontrados: {Fore.WHITE}{Style.BRIGHT}{len(archivos)}{Style.RESET_ALL}")
        
        # Mostrar variables/ejecuciones si existen
        tiene_vars = any(v for v in ejecuciones if v)
        if tiene_vars:
            captured_print()
            if len(ejecuciones) > 1:
                captured_print(f"{Fore.YELLOW}🔄 {len(ejecuciones)} ejecuciones definidas:{Style.RESET_ALL}")
                for ejec_idx, ejec_vars in enumerate(ejecuciones, 1):
                    captured_print(f"   {Fore.CYAN}Ejecucion_{ejec_idx}:{Style.RESET_ALL}")
                    for var_nombre, var_valor in ejec_vars.items():
                        valor_mostrar = str(var_valor)
                        if len(valor_mostrar) > 50:
                            valor_mostrar = valor_mostrar[:47] + "..."
                        captured_print(f"      {Fore.CYAN}{var_nombre}:{Style.RESET_ALL} {valor_mostrar}")
            else:
                captured_print(f"{Fore.YELLOW}🛠️ Variables definidas:{Style.RESET_ALL}")
                for var_nombre, var_valor in ejecuciones[0].items():
                    valor_mostrar = str(var_valor)
                    if len(valor_mostrar) > 60:
                        valor_mostrar = valor_mostrar[:57] + "..."
                    captured_print(f"   {Fore.CYAN}{var_nombre}:{Style.RESET_ALL} {valor_mostrar}")
        
        captured_print()
        
        # Mostrar la lista de archivos con subcarpetas y detección individual de tipo
        archivos_con_tipos = []
        for archivo in archivos:
            archivo_nombre = os.path.basename(archivo)
            # Mostrar el directorio relativo al workspace, no a la ruta del paso
            archivo_relativo_workspace = os.path.relpath(archivo, workspace)
            directorio_archivo = os.path.dirname(archivo_relativo_workspace)
            
            if directorio_archivo and directorio_archivo != '.':
                script_info = f"({directorio_archivo}/) {archivo_nombre}"
            else:
                script_info = archivo_nombre
            
            # Si es detección automática, detectar el tipo para este archivo específico
            tipo_archivo_info = ""
            tipo_archivo_detectado = None
            if sub_tipo == 'auto':
                try:
                    # Leer el contenido del archivo individual
                    contenido_archivo = None
                    for encoding in ['utf-8', 'utf-8-sig', 'latin1', 'cp1252']:
                        try:
                            with open(archivo, 'r', encoding=encoding) as f:
                                contenido_archivo = f.read()
                            break
                        except UnicodeDecodeError:
                            continue
                    
                    if contenido_archivo is not None:
                        tipo_archivo_detectado = auto_detect_query_type(contenido_archivo)
                        
                        # Mapear el tipo detectado a información legible
                        if tipo_archivo_detectado == 'mix':
                            tipo_archivo_info = f" {Fore.CYAN}(SELECT + control/DML){Style.RESET_ALL}"
                        elif tipo_archivo_detectado == 'multiselect':
                            tipo_archivo_info = f" {Fore.CYAN}(múltiples SELECT){Style.RESET_ALL}"
                        elif tipo_archivo_detectado == 'select':
                            tipo_archivo_info = f" {Fore.CYAN}(SELECT){Style.RESET_ALL}"
                        elif tipo_archivo_detectado == 'non_select':
                            tipo_archivo_info = f" {Fore.CYAN}(sin resultado: control/DML){Style.RESET_ALL}"
                        elif tipo_archivo_detectado == 'definition':
                            tipo_archivo_info = f" {Fore.CYAN}(DDL){Style.RESET_ALL}"
                        else:
                            tipo_archivo_info = f" {Fore.CYAN}({tipo_archivo_detectado}){Style.RESET_ALL}"
                    else:
                        tipo_archivo_info = f" {Fore.RED}(error lectura){Style.RESET_ALL}"
                        tipo_archivo_detectado = 'auto'  # fallback
                        
                except Exception as e:
                    tipo_archivo_info = f" {Fore.RED}(error: {str(e)[:20]}...){Style.RESET_ALL}"
                    tipo_archivo_detectado = 'auto'  # fallback
            else:
                # Si no es auto, usar el subtipo manual
                tipo_archivo_detectado = sub_tipo
            
            # Detectar el encoding del archivo
            try:
                encoding_detectado = detect_file_encoding(archivo)
                encoding_info = f" {Fore.GREEN}{encoding_detectado}{Style.RESET_ALL}"
            except Exception as e:
                encoding_info = f" {Fore.RED}(encoding error){Style.RESET_ALL}"
            
            # Almacenar la información del archivo y su tipo detectado
            archivos_con_tipos.append((archivo, tipo_archivo_detectado))
            
            captured_print(f"    {Fore.BLUE}📄 {script_info}{tipo_archivo_info}{encoding_info}{Style.RESET_ALL}")
        
        resultados = []

        if simular is False:
            if not confirmar_ejecucion():
                captured_print(f"{Fore.YELLOW}⏭️  Paso omitido por el usuario{Style.RESET_ALL}")
                return resultados

            # Copiar archivos fuente al directorio Fuente del paso
            fuente_dir = os.path.join(current_run_dir, paso, "Fuente")
            os.makedirs(fuente_dir, exist_ok=True)
            archivos_copiados = 0
            for archivo_fuente, _ in archivos_con_tipos:
                try:
                    shutil.copy2(archivo_fuente, fuente_dir)
                    archivos_copiados += 1
                    if debug_mode:
                        ruta_relativa = os.path.relpath(fuente_dir, workspace)
                        captured_print(f"{Fore.CYAN}    DEBUG: Fuente copiada: {os.path.basename(archivo_fuente)} → {ruta_relativa}/{Style.RESET_ALL}")
                except Exception as e:
                    captured_print(f"{Fore.YELLOW}    ⚠️  No se pudo copiar fuente {os.path.basename(archivo_fuente)}: {str(e)}{Style.RESET_ALL}")
            if archivos_copiados > 0:
                ruta_relativa = os.path.relpath(fuente_dir, workspace)
                captured_print(f"{Fore.CYAN}📁 Fuentes copiadas en: {ruta_relativa} ({archivos_copiados} archivo(s)){Style.RESET_ALL}")

        for archivo, tipo_archivo_detectado in archivos_con_tipos:
            if simular:
                # En simulación, agregar a resultados con el tipo detectado
                resultados.append((paso, archivo, "Simulado"))
            else:
                # Si está activada la confirmación por script, preguntar antes de cada uno
                if confirm_each_script:
                    archivo_nombre = os.path.basename(archivo)
                    if not confirmar_ejecucion(f"¿Desea ejecutar el script '{archivo_nombre}'?"):
                        captured_print(f"{Fore.YELLOW}    ⏭️  Script '{archivo_nombre}' omitido por el usuario{Style.RESET_ALL}")
                        resultados.append((paso, archivo, "Omitido"))
                        continue

                # Iterar sobre cada ejecución definida (Ejecucion_1..N, o única si no hay patrón)
                for ejec_idx, ejec_vars in enumerate(ejecuciones, 1):
                    if len(ejecuciones) > 1:
                        captured_print(f"{Fore.CYAN}  ▶ Ejecucion_{ejec_idx}/{len(ejecuciones)}{Style.RESET_ALL}")

                    max_reintentos_script = 3
                    segundos_espera_reintento = 10

                    for intento_script in range(1, max_reintentos_script + 1):
                        exito, exec_info = ejecutar_script(
                            servidor,
                            base_datos,
                            ruta,
                            archivo,
                            tipo_query or 'simplequery',  # Usar tipo_query o valor por defecto
                            tipo_archivo_detectado,  # Usar el tipo detectado para este archivo específico
                            result_dir=os.path.join(current_run_dir, paso),
                            extension=extension,
                            variables=ejec_vars,  # Pasar las variables de esta ejecución
                            capturar_plan=capturar_plan,
                            capturar_estadisticas=capturar_estadisticas
                        )

                        if exito == "Correcta":
                            break

                        if auto_execute_all or not interactive_mode:
                            if intento_script >= max_reintentos_script:
                                captured_print(
                                    f"{Fore.RED}❌ '{os.path.basename(archivo)}' falló tras {max_reintentos_script} intento(s).{Style.RESET_ALL}"
                                )
                                break

                            captured_print(
                                f"{Fore.CYAN}🔄 Reintentando '{os.path.basename(archivo)}' en {segundos_espera_reintento} segundos... "
                                f"({intento_script}/{max_reintentos_script}){Style.RESET_ALL}"
                            )
                            time.sleep(segundos_espera_reintento)
                            continue

                        if not confirmar_ejecucion(f"❗ El script falló. ¿Desea reintentar '{os.path.basename(archivo)}'?"):
                            break

                        captured_print(f"{Fore.CYAN}🔄 Reintentando '{os.path.basename(archivo)}'...{Style.RESET_ALL}")
                    # Almacenar información de ejecución para el reporte
                    execution_details[paso]['archivos_ejecutados'].append(exec_info)
                    resultados.append((paso, archivo, exito))

        # Guardar resultados de este paso en ambos logs (solo si no es simulación y hay resultados)
        if not simular and resultados:
            # Escribir cada resultado al log consolidado y al log del paso
            for paso_nombre, archivo, resultado in resultados:
                write_to_consolidated_log(workspace, paso_nombre, archivo, resultado)
                write_to_step_log(workspace, paso_nombre, archivo, resultado)
            
    return resultados

def mostrar_informacion_paso_mejorada(paso, servidor, base_datos, ruta, tipo, tipo_query, sub_tipo, archivos, variables=None, simular=False):
    """
    Muestra la información del paso de forma organizada y con colores
    """
    # Determinar el tipo de detección
    deteccion_tipo = ""
    if sub_tipo == 'auto':
        deteccion_tipo = f" {Fore.CYAN}(detección automática){Style.RESET_ALL}"
    elif sub_tipo in ['select', 'noSelect', 'definition']:
        deteccion_tipo = f" {Fore.YELLOW}(manual){Style.RESET_ALL}"
    
    # Mostrar encabezado del paso
    print(f"{Fore.BLUE}┌─────────────────────────────────────────────────────────────{Style.RESET_ALL}")
    print(f"{Fore.BLUE}│{Style.RESET_ALL} {Fore.CYAN}📋 PASO:{Style.RESET_ALL} {Fore.WHITE}{Style.BRIGHT}{paso}{Style.RESET_ALL}")
    print(f"{Fore.BLUE}├─────────────────────────────────────────────────────────────{Style.RESET_ALL}")
    
    # Información del servidor y base de datos
    servidor_corto = servidor.split('.')[0] if '.' in servidor else servidor
    base_datos_corta = base_datos.split('.')[-1] if '.' in base_datos else base_datos
    
    print(f"{Fore.BLUE}│{Style.RESET_ALL} {Fore.GREEN}🖥️  Servidor:{Style.RESET_ALL} {servidor_corto}")
    print(f"{Fore.BLUE}│{Style.RESET_ALL} {Fore.GREEN}🗄️  Base de datos:{Style.RESET_ALL} {base_datos_corta}")
    print(f"{Fore.BLUE}│{Style.RESET_ALL} {Fore.GREEN}📁 Directorio:{Style.RESET_ALL} {ruta}")
    print(f"{Fore.BLUE}│{Style.RESET_ALL} {Fore.GREEN}⚙️  Tipo:{Style.RESET_ALL} {tipo} | {Fore.GREEN}TipoQuery:{Style.RESET_ALL} {tipo_query or 'N/A'} | {Fore.GREEN}Subtipo:{Style.RESET_ALL} {sub_tipo}{deteccion_tipo}")
    
    # Mostrar variables si las hay
    if variables:
        mostrar_variables(variables, paso)
    
    # Mostrar información de archivos
    if isinstance(archivos, list) and len(archivos) > 0:
        print(f"{Fore.BLUE}│{Style.RESET_ALL} {Fore.YELLOW}📄 Archivos SQL encontrados:{Style.RESET_ALL} {Fore.WHITE}{Style.BRIGHT}{len(archivos)}{Style.RESET_ALL}")
        
        # Mostrar hasta 5 archivos
        for idx, archivo in enumerate(archivos[:5], 1):
            archivo_nombre = os.path.basename(archivo)
            
            # Obtener la subcarpeta relativa desde el directorio base
            archivo_relativo = os.path.relpath(archivo, ruta)
            directorio_archivo = os.path.dirname(archivo_relativo)
            
            # Si el archivo está en una subcarpeta, mostrarla al inicio
            if directorio_archivo and directorio_archivo != '.':
                print(f"{Fore.BLUE}│{Style.RESET_ALL}    {Fore.CYAN}{idx}.{Style.RESET_ALL} {Fore.BLUE}({directorio_archivo}/){Style.RESET_ALL} {archivo_nombre}")
            else:
                # Archivo en el directorio raíz
                print(f"{Fore.BLUE}│{Style.RESET_ALL}    {Fore.CYAN}{idx}.{Style.RESET_ALL} {archivo_nombre}")
        
        # Si hay más archivos, mostrar indicador
        if len(archivos) > 5:
            print(f"{Fore.BLUE}│{Style.RESET_ALL}    {Fore.MAGENTA}... y {len(archivos) - 5} archivos más{Style.RESET_ALL}")
    else:
        print(f"{Fore.BLUE}│{Style.RESET_ALL} {Fore.RED}❌ No se encontraron archivos SQL{Style.RESET_ALL}")
    
    print(f"{Fore.BLUE}└─────────────────────────────────────────────────────────────{Style.RESET_ALL}")
    print()
    
    # Mostrar estado de simulación o ejecución
    if simular:
        print(f"{Fore.MAGENTA}🔍 SIMULANDO EJECUCIÓN...{Style.RESET_ALL}")
    else:
        print(f"{Fore.GREEN}⚡ EJECUTANDO...{Style.RESET_ALL}")
    print()

def confirmar_ejecucion(mensaje="¿Desea ejecutar este paso?"):
    """
    Función helper para solicitar confirmación al usuario de forma consistente
    Maneja interrupciones para evitar conflictos con procesos concurrentes
    """
    global interactive_mode, auto_execute_all
    
    if not interactive_mode:
        # En modo no interactivo (web/GUI), ejecutar automáticamente
        print(f"{Fore.CYAN}🤖 {mensaje} (modo automático: Sí){Style.RESET_ALL}")
        return True
    
    if auto_execute_all:
        # En modo de ejecución automática, no preguntar por cada paso
        print(f"{Fore.CYAN}🚀 {mensaje} (ejecución automática: Sí){Style.RESET_ALL}")
        return True
    
    # Intentar obtener respuesta del usuario con manejo robusto de interrupciones
    max_intentos = 3
    for intento in range(max_intentos):
        try:
            print(f"{Fore.YELLOW}❓ {mensaje}{Style.RESET_ALL}")
            if intento > 0:
                print(f"{Fore.CYAN}   💡 Tip: Si hay interferencia de otros procesos, presiona 'y' rápidamente{Style.RESET_ALL}")
            
            respuesta = input(f"{Fore.WHITE}   Respuesta (y/n): {Style.RESET_ALL}")
            
            if respuesta.upper() == "Y":
                print(f"{Fore.GREEN}   ✅ Confirmado - Procediendo...{Style.RESET_ALL}")
                return True
            elif respuesta.upper() == "N":
                print(f"{Fore.YELLOW}   ⏭️  Operación cancelada{Style.RESET_ALL}")
                return False
            else:
                print(f"{Fore.RED}   ❌ Respuesta inválida. Use 'y' para Sí o 'n' para No{Style.RESET_ALL}")
                continue
                
        except KeyboardInterrupt:
            print(f"\n{Fore.ORANGE}⚠️  Interrupción detectada (Ctrl+C){Style.RESET_ALL}")
            
            if intento < max_intentos - 1:
                print(f"{Fore.YELLOW}   🔄 Reintentando... ({intento + 1}/{max_intentos}){Style.RESET_ALL}")
                print(f"{Fore.CYAN}   💡 Si ejecutaste otro proceso, espera un momento y responde{Style.RESET_ALL}")
                time.sleep(1)  # Pausa breve para permitir estabilización
                continue
            else:
                print(f"{Fore.RED}   ❌ Demasiadas interrupciones. Cancelando operación.{Style.RESET_ALL}")
                return False
                
        except EOFError:
            print(f"\n{Fore.RED}   ❌ Error de entrada. Terminal puede estar siendo usada por otro proceso.{Style.RESET_ALL}")
            if intento < max_intentos - 1:
                print(f"{Fore.YELLOW}   🔄 Reintentando... ({intento + 1}/{max_intentos}){Style.RESET_ALL}")
                time.sleep(2)
                continue
            else:
                print(f"{Fore.RED}   ❌ No se puede obtener respuesta del usuario. Cancelando.{Style.RESET_ALL}")
                return False
    
    # Si llegamos aquí, se agotaron los intentos
    print(f"{Fore.RED}   ❌ No se pudo obtener una respuesta válida. Cancelando operación.{Style.RESET_ALL}")
    return False

def main():
    global workspace, execution_timestamp  # Declarar que se va a usar la variable global
    
    # Registrar manejador de señal para Ctrl+C (puede no aplicar en Windows)
    try:
        signal.signal(signal.SIGINT, handle_signal)
    except (ValueError, OSError, RuntimeError):
        pass
    
    # Generar timestamp único para esta ejecución
    execution_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # obtener parámetros de la línea de comandos, si no existen se usan los valores por defecto
    parser = argparse.ArgumentParser(description='Ejecutar un plan de ejecución')
    # parser.add_argument('servidor', type=str, help='Servidor de la base de datos')
    parser.add_argument('--plan', type=str, default='**/Plan.yml',help='Plan de ejecución')
    parser.add_argument('--debug', action='store_true', help='Activar mensajes de debug detallados')
    parser.add_argument('--report-only', action='store_true', help='Generar solo reporte consolidado sin ejecutar scripts')
    args = parser.parse_args()
    
    # Establecer modo debug
    set_debug_mode(args.debug)
    
    # Detectar procesos concurrentes y advertir al usuario
    procesos_concurrentes = detectar_procesos_concurrentes()
    if procesos_concurrentes > 0:
        print(f"{Fore.YELLOW}   ⏸️  Pausa de 2 segundos para revisar advertencias...{Style.RESET_ALL}")
        time.sleep(2)
    
    print(f"args.plan: {args.plan}")
    
    # Si está activado report-only, generar solo el reporte consolidado
    if args.report_only:
        print(f"{Fore.CYAN}📊 Modo REPORTE CONSOLIDADO activado - Generando reporte de todas las ejecuciones...{Style.RESET_ALL}")
        print()
        
        # Si es un directorio específico, usar ese
        if args.plan.startswith('workspace/'):
            workspace_path = args.plan
        else:
            # Buscar el primer workspace con Plan.yml
            planes_temp = glob.glob('workspace/'+args.plan, recursive=True)
            if planes_temp:
                workspace_path = os.path.dirname(planes_temp[0])
            else:
                print(f"{Fore.RED}❌ No se encontró ningún Plan.yml{Style.RESET_ALL}")
                return
        
        result_dir = os.path.join(workspace_path, 'Result')
        if os.path.exists(result_dir):
            print(f"{Fore.CYAN}📁 Directorio Result encontrado: {os.path.relpath(result_dir, workspace_path)}{Style.RESET_ALL}")
            
            # Limpiar carpetas vacías
            print(f"{Fore.YELLOW}🧹 Limpiando carpetas vacías...{Style.RESET_ALL}")
            limpiar_carpetas_vacias(result_dir)
            
            # Generar reporte consolidado
            generar_reporte_consolidado(result_dir)
            
            print()
            print(f"{Fore.GREEN}✅ Proceso completado exitosamente{Style.RESET_ALL}")
        else:
            print(f"{Fore.RED}❌ Directorio Result no encontrado en {workspace_path}{Style.RESET_ALL}")
        
        return

    # Si es un directorio específico, buscar Plan.yml dentro de él
    if args.plan.startswith('workspace/'):
        plan_path = os.path.join(args.plan, 'Plan.yml')
        if os.path.exists(plan_path):
            planes = [plan_path]
        else:
            planes = []
    else:
        planes = glob.glob('workspace/'+args.plan, recursive=True)

    # Inicializar colorama
    init(autoreset=True)
    
    # Crear la carpeta Result si no existe
    # crear_carpeta_result()
    
    # Buscar el archivo Plan.yml en cualquier subcarpeta dentro de workspace
    #planes = glob.glob('workspace/**/Plan.yml', recursive=True)

    print(f"planes: {planes}")

    if not planes:
        print("Archivo Plan.yml no encontrado")
        return  
    
    for ruta_archivo in planes:
        print("=" * 230)
        try:
            if ruta_archivo:
                # Limpiar detalles de ejecución para este plan
                global execution_details, current_run_dir
                execution_details = {}
                current_run_dir = ""  # Resetear para el nuevo plan
                
                workspace = os.path.dirname(ruta_archivo)  # Actualizar el valor global de workspace
                print(f"Archivo encontrado: {ruta_archivo}")
                print(f"Carpeta encontrada: {workspace}")

                # Crear la carpeta Result y el Run actual
                crear_carpeta_result()
                
                plan = leer_plan_yml(ruta_archivo)
            
            # Imprimir los detalles del YAML
            imprimir_detalles(plan)

            pasos = plan['Pasos']
            
            # Mostrar header mejorado del TK
            print()
            print(f"{Fore.MAGENTA}╔══════════════════════════════════════════════════════════════════════════════════╗{Style.RESET_ALL}")
            print(f"{Fore.MAGENTA}║                           🚀 PLAN EXECUTOR 2.0                                   ║{Style.RESET_ALL}")
            print(f"{Fore.MAGENTA}╠══════════════════════════════════════════════════════════════════════════════════╣{Style.RESET_ALL}")
            print(f"{Fore.MAGENTA}║{Style.RESET_ALL} {Fore.WHITE}{Style.BRIGHT}📋 TK:{Style.RESET_ALL} {plan['TK']:<70} {Fore.MAGENTA}║{Style.RESET_ALL}")
            print(f"{Fore.MAGENTA}║{Style.RESET_ALL} {Fore.WHITE}{Style.BRIGHT}📁 Workspace:{Style.RESET_ALL} {workspace:<62} {Fore.MAGENTA}║{Style.RESET_ALL}")
            descripcion = plan.get('Descripción', plan.get('Descripcion', ''))
            print(f"{Fore.MAGENTA}║{Style.RESET_ALL} {Fore.WHITE}{Style.BRIGHT}📝 Descripción:{Style.RESET_ALL} {descripcion:<60} {Fore.MAGENTA}║{Style.RESET_ALL}")
            print(f"{Fore.MAGENTA}╚══════════════════════════════════════════════════════════════════════════════════╝{Style.RESET_ALL}")
            print()
            
            resultados_totales = []

            for paso, detalles in pasos.items():
                resultados_totales.extend(procesar_paso(paso, detalles, simular=True))

            # preguntar si se desea ejecutar el plan
            print(f"{Fore.BLUE}{'─'*80}{Style.RESET_ALL}")
            print(f"{Fore.CYAN}🤔 CONFIRMACIÓN DE EJECUCIÓN{Style.RESET_ALL}")
            print(f"{Fore.BLUE}{'─'*80}{Style.RESET_ALL}")
            
            if confirmar_ejecucion("¿Desea proceder con la ejecución del plan completo?"):
                # Preguntar por el modo de ejecución
                print(f"{Fore.BLUE}{'─'*80}{Style.RESET_ALL}")
                print(f"{Fore.CYAN}⚙️  MODO DE EJECUCIÓN{Style.RESET_ALL}")
                print(f"{Fore.BLUE}{'─'*80}{Style.RESET_ALL}")
                print(f"{Fore.YELLOW}❓ ¿Cómo desea ejecutar los pasos?{Style.RESET_ALL}")
                print(f"{Fore.WHITE}   1) Automático - Ejecutar todos los pasos sin confirmación{Style.RESET_ALL}")
                print(f"{Fore.WHITE}   2) Paso a paso - Confirmar cada paso individualmente{Style.RESET_ALL}")
                print(f"{Fore.WHITE}   3) Granular - Confirmar cada PASO y cada SCRIPT individualmente{Style.RESET_ALL}")
                
                modo_respuesta = input(f"{Fore.WHITE}   Seleccione (1/2/3): {Style.RESET_ALL}")
                
                if modo_respuesta == "1":
                    set_auto_execute_mode(True)
                    set_confirm_each_script_mode(False)
                    print(f"{Fore.GREEN}   ✅ Modo automático seleccionado - Todos los pasos se ejecutarán sin confirmación{Style.RESET_ALL}")
                elif modo_respuesta == "3":
                    set_auto_execute_mode(False)
                    set_confirm_each_script_mode(True)
                    print(f"{Fore.GREEN}   ✅ Modo granular seleccionado - Se confirmará cada paso y cada script individualmente{Style.RESET_ALL}")
                else:
                    set_auto_execute_mode(False)
                    set_confirm_each_script_mode(False)
                    print(f"{Fore.CYAN}   ✅ Modo paso a paso seleccionado - Se confirmará cada paso individualmente{Style.RESET_ALL}")
                
                print()
                # ejecutar el plan 
                print(f"{Fore.GREEN}✨ INICIANDO EJECUCIÓN DEL PLAN...{Style.RESET_ALL}")
                print()
                
                # Activar captura de salida de consola
                global capturing_output, console_output
                capturing_output = True
                console_output = []
                execution_start_time = time.time()
                
                for paso, detalles in pasos.items():
                    resultados_totales.extend(procesar_paso(paso, detalles))

                elapsed_time = time.time() - execution_start_time
                # Desactivar captura
                capturing_output = False

                print(f"{Fore.GREEN}┌──────────────────────────────────────────────────────────────────────────────────{Style.RESET_ALL}")
                print(f"{Fore.GREEN}│ 🎉 EJECUCIÓN COMPLETADA{Style.RESET_ALL}")
                print(f"{Fore.GREEN}│{Style.RESET_ALL} {Fore.WHITE}Reporte de ejecución generado exitosamente{Style.RESET_ALL}")
                print(f"{Fore.GREEN}└──────────────────────────────────────────────────────────────────────────────────{Style.RESET_ALL}")
                print()
                
                # Generar reporte en Markdown
                generate_markdown_report(workspace, plan, execution_details, resultados_totales, console_output, elapsed_time)
                
                # Limpiar carpetas vacías
                result_dir = os.path.join(workspace, 'Result')
                limpiar_carpetas_vacias(result_dir)
                
                # Generar reporte consolidado
                generar_reporte_consolidado(result_dir)
            else:
                print(f"{Fore.YELLOW}⏭️  Ejecución del plan cancelada{Style.RESET_ALL}")
                
                # Intentar eliminar Run_X completo cuando se cancela
                if current_run_dir and os.path.exists(current_run_dir):
                    try:
                        shutil.rmtree(current_run_dir)
                        print(f"{Fore.YELLOW}🗑️  Carpeta de ejecución eliminada: {os.path.relpath(current_run_dir)}{Style.RESET_ALL}")
                    except Exception as e:
                        if debug_mode:
                            print(f"{Fore.YELLOW}DEBUG: No se pudo eliminar carpeta: {e}{Style.RESET_ALL}")
                
                # Limpiar Result si quedó vacío
                if workspace:
                    try:
                        result_dir = os.path.join(workspace, 'Result')
                        if os.path.exists(result_dir) and not os.listdir(result_dir):
                            shutil.rmtree(result_dir)
                            print(f"{Fore.YELLOW}🗑️  Directorio Result eliminado (vacío){Style.RESET_ALL}")
                    except Exception as e:
                        if debug_mode:
                            print(f"{Fore.YELLOW}DEBUG: Error limpiando Result: {e}{Style.RESET_ALL}")
        except Exception as e:
            print(f"{Fore.RED}❌ Error durante la ejecución: {e}{Style.RESET_ALL}")
            if debug_mode:
                import traceback
                traceback.print_exc()
            
            # Limpiar carpeta actual en caso de error
            if current_run_dir and os.path.exists(current_run_dir):
                try:
                    shutil.rmtree(current_run_dir)
                    print(f"{Fore.YELLOW}🗑️  Carpeta de ejecución eliminada por error: {os.path.relpath(current_run_dir)}{Style.RESET_ALL}")
                except Exception as e:
                    if debug_mode:
                        print(f"{Fore.YELLOW}DEBUG: No se pudo eliminar carpeta: {e}{Style.RESET_ALL}")
            
            # Limpiar Result si quedó vacío
            if workspace:
                try:
                    result_dir = os.path.join(workspace, 'Result')
                    if os.path.exists(result_dir) and not os.listdir(result_dir):
                        shutil.rmtree(result_dir)
                except Exception as e:
                    if debug_mode:
                        print(f"{Fore.YELLOW}DEBUG: Error limpiando Result: {e}{Style.RESET_ALL}")
    

if __name__ == "__main__":
    main()