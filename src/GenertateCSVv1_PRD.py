import argparse
import logging
import os
import re
import struct
import time
from datetime import datetime

import pandas as pd
import pyodbc
from azure.identity import AzureCliCredential, DeviceCodeCredential, InteractiveBrowserCredential
import chardet
from colorama import init, Fore, Style
try:
    from ssl_preload import ensure_driver_ssl
except ImportError:  # ejecutado como src/GenertateCSVv1_PRD.py desde la raíz
    from src.ssl_preload import ensure_driver_ssl

# Consola Windows (cp1252) + logs con emoji = UnicodeEncodeError: UTF-8 aquí
# (protege también a tools/diagnose_connect.py, que importa este módulo).
try:
    from platform_compat import ensure_utf8_stdio as _ensure_utf8_stdio
except ImportError:
    from src.platform_compat import ensure_utf8_stdio as _ensure_utf8_stdio
_ensure_utf8_stdio()

# TLS corporativo (proxies con CA propia): usar el almacén del SO para que
# azure-identity/MSAL no rechacen el certificado interceptado. El `import`
# solo no basta (el __init__ viene vacío; lo que inyecta es el .pth al
# arrancar), así que se fuerza la inyección aquí. No-op si el paquete no
# está instalado; la verificación sigue activada en todos los casos.
try:
    from pip_system_certs.wrapt_requests import inject_truststore as _inject_truststore
    _inject_truststore()
except Exception:  # noqa: BLE001 - entorno sin el paquete: sigue con certifi
    pass

import traceback

# Variable global para controlar mensajes debug
DEBUG_MODE = False

# Variables para captura de salida
console_output = None
capturing_output = False

def captured_print(*args, **kwargs):
    """Función print personalizada que captura la salida"""
    global console_output, capturing_output
    
    # Comportamiento normal de print
    original_print = print
    original_print(*args, **kwargs)
    
    # Si estamos capturando y hay un objeto console_output, también guardar
    if capturing_output and console_output is not None:
        # Convertir argumentos a string como lo hace print
        output = ' '.join(str(arg) for arg in args)
        if kwargs.get('end', '\n') == '\n':
            output += '\n'
        # Limpiar códigos ANSI para el reporte
        import re
        ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
        clean_output = ansi_escape.sub('', output)
        console_output.append(clean_output)

def set_capture_output(output_list, capture_flag):
    """Función para configurar la captura de salida desde main.py"""
    global console_output, capturing_output
    console_output = output_list
    capturing_output = capture_flag

# Inicializar colorama
init(autoreset=True)

# Declaración de la constante
DATE_FORMAT = '%Y%m%d_%H%M%S'

def generate_unique_filename(result_dir, base_name, extension):
    """
    Genera un nombre de archivo único evitando sobrescribir archivos existentes.
    Añade un contador incremental si el archivo ya existe.
    """
    timestamp = datetime.now().strftime(DATE_FORMAT)
    filename = f"{base_name}-{timestamp}.{extension}"
    full_path = os.path.join(result_dir, filename)
    
    # Si el archivo no existe, usar el nombre original
    if not os.path.exists(full_path):
        return filename, full_path
    
    # Si existe, añadir contador incremental
    counter = 1
    while True:
        filename_with_counter = f"{base_name}-{timestamp}-{counter:02d}.{extension}"
        full_path_with_counter = os.path.join(result_dir, filename_with_counter)
        
        if not os.path.exists(full_path_with_counter):
            return filename_with_counter, full_path_with_counter
        
        counter += 1
        
        # Protección contra bucle infinito (max 99 archivos con mismo timestamp)
        if counter > 99:
            # Usar microsegundos para hacer el nombre único
            timestamp_micro = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
            filename_unique = f"{base_name}-{timestamp_micro}.{extension}"
            full_path_unique = os.path.join(result_dir, filename_unique)
            return filename_unique, full_path_unique

def parse_arguments():
    parser = argparse.ArgumentParser(description='Generar CSV desde una base de datos SQL.')
    parser.add_argument('--server', required=True, help='Nombre del servidor SQL')
    parser.add_argument('--database', required=True, help='Nombre de la base de datos SQL')
    parser.add_argument('--sql_file', required=True, help='Archivo SQL con la consulta')
    parser.add_argument('--split_semicolon', required=False, help='Dividir las consultas por ;', action='store_true')
    parser.add_argument('--tipo_query_select', required=False, help='El tipo de consulta, si es select, exporta la data', choices=['true', 'false', 'definition', 'auto'], default=None)
    parser.add_argument('--result_dir', required=False, help='Directorio de resultados', default='Result')
    parser.add_argument('--extension', required=False, help='Extensión para archivos de exportación (csv, sql, txt, etc.)', default=None)
    return parser.parse_args()


def detect_file_encoding(filepath):
    """Detecta la codificación de un archivo con fallback robusto"""
    with open(filepath, 'rb') as f:
        raw_data = f.read()
        
        # Para archivos .sql, priorizar UTF-8 y probar primero
        if filepath.lower().endswith('.sql'):
            # Intentar UTF-8 primero para archivos SQL
            try:
                raw_data.decode('utf-8')
                # Si funciona sin errores, usar UTF-8
                return 'utf-8'
            except UnicodeDecodeError:
                # Si falla UTF-8, continuar con chardet
                pass
        
        result = chardet.detect(raw_data)
        detected_encoding = result['encoding']
        confidence = result['confidence']
        
        # Si chardet tiene poca confianza O detecta un encoding problemático, intentar con encodings comunes
        if confidence < 0.8 or detected_encoding.lower() in ['iso-8859-1', 'windows-1252']:
            # Lista de encodings a probar en orden de probabilidad
            encodings_to_try = ['utf-8', 'utf-8-sig', 'iso-8859-1', 'windows-1252', 'cp1252']
            
            for encoding in encodings_to_try:
                try:
                    raw_data.decode(encoding)
                    return encoding
                except UnicodeDecodeError:
                    continue
        
        return detected_encoding if detected_encoding else 'utf-8'

def read_file_with_encoding_detection(filepath):
    """Lee un archivo detectando automáticamente su codificación"""
    encoding = detect_file_encoding(filepath)
    with open(filepath, 'r', encoding=encoding) as f:
        return f.read()

def read_sql_file(sql_file, split_for_semicolon=True):
    captured_print(f"🔄 Split semicolon: {split_for_semicolon}")

    encoding = detect_file_encoding(sql_file)
    # El encoding ya se loggea en sql_execute, no duplicar aquí

    with open(sql_file, 'r', encoding=encoding) as file:
        content = file.read()
        
        # Detectar si hay separadores GO en el archivo
        go_pattern = re.compile(r'(?mi)^\s*GO\s*$')
        has_go_separators = bool(go_pattern.search(content))
        
        if has_go_separators:
            print("Found GO separators - splitting by GO (like SSMS)")
            # Dividir por GO pero mantener cada batch como una unidad
            # Usar finditer para obtener las posiciones de los GO
            batches = []
            query_lines = []
            
            # Obtener todas las líneas del contenido
            lines = content.split('\n')
            current_line_num = 1
            current_batch_lines = []
            current_batch_start_line = 1
            
            for line in lines:
                if go_pattern.match(line):
                    # Encontramos un GO - guardar el batch anterior si existe
                    if current_batch_lines:
                        batch_text = '\n'.join(current_batch_lines).strip()
                        if batch_text:
                            batches.append(batch_text)
                            query_lines.append(current_batch_start_line)
                        current_batch_lines = []
                    current_batch_start_line = current_line_num + 1
                else:
                    if line.strip():  # Solo agregar líneas no vacías
                        current_batch_lines.append(line)
                current_line_num += 1
            
            # No olvidar el último batch
            if current_batch_lines:
                batch_text = '\n'.join(current_batch_lines).strip()
                if batch_text:
                    batches.append(batch_text)
                    query_lines.append(current_batch_start_line)
            
            # Retornar list of tuples (query, line_number)
            return list(zip(batches, query_lines))
        else:
            # Si no hay GO, usar el comportamiento original
            if split_for_semicolon:
                captured_print("Splitting queries by semicolon")
                queries = content.split(';')
                return [(q, 1) for q in queries if q.strip()]  # Retornar tuplas (query, line)
            else:
                print("Returning the whole file as a single query")
                return [(content, 1)]  # Retornar tupla (content, line)


def convert_datetimeoffset(value: bytes) -> str:
    """Convert SQL_SS_TIMESTAMPOFFSET to text without losing 100 ns precision."""
    year, month, day, hour, minute, second, fraction, tz_hour, tz_minute = struct.unpack(
        '=h5HI2h', value,
    )
    offset_minutes = tz_hour * 60 + tz_minute
    sign = '-' if offset_minutes < 0 else '+'
    offset_hours, offset_remainder = divmod(abs(offset_minutes), 60)
    # ODBC stores fractions as nanoseconds; datetime only supports microseconds.
    return (
        f'{year:04d}-{month:02d}-{day:02d} '
        f'{hour:02d}:{minute:02d}:{second:02d}.{fraction // 100:07d} '
        f'{sign}{offset_hours:02d}:{offset_remainder:02d}'
    )


def create_connection_with_encoding(server, database, token, encoding_strategy="utf-8"):
    """Crear conexión con estrategia de codificación específica"""
    conn_string, attrs_before = build_connection_string(server, database, token)

    # Preload OpenSSL (macOS): el driver 18 lo busca por nombre simple y falla
    # con "OpenSSL library could not be loaded" si Homebrew no está en la ruta
    # del loader. Best-effort: nunca debe impedir el connect.
    try:
        ensure_driver_ssl()
    except Exception:
        pass

    try:
        conn = pyodbc.connect(conn_string, attrs_before=attrs_before)
        # SQL_SS_TIMESTAMPOFFSET (-155) is not decoded natively by pyodbc.
        conn.add_output_converter(-155, convert_datetimeoffset)
        
        if encoding_strategy == "utf-8":
            # CONFIGURACIÓN CRÍTICA PARA LECTURA DE UNICODE
            # Problema: pyodbc corrompe caracteres Unicode al LEER de SQL Server
            # Solución: Configurar decodificación basada en collation SQL_Latin1_General_CP1_CI_AS
            
            # 1. CRITICAL FIX: SQL Server Azure usa Latin1 collation pero almacena UTF-8
            # Configurar decoding para strings SQL_CHAR (varchar/char) como Latin-1 primero
            conn.setdecoding(pyodbc.SQL_CHAR, encoding='latin-1')
            
            # 2. Configurar decoding para strings Unicode SQL_WCHAR (nvarchar/nchar) como UTF-8  
            conn.setdecoding(pyodbc.SQL_WCHAR, encoding='utf-8')
            
            # 3. NO llamar setencoding: Python 3 str es Unicode, pyodbc usa SQLExecDirectW automáticamente
            # Llamar setencoding(str, 'utf-8') forzaba modo ANSI (SQLExecDirect) → SQL Server
            # recibía bytes UTF-8 raw y los interpretaba como Latin-1, corrompiendo los caracteres.
            # Sin setencoding, el comportamiento es idéntico a SSMS y VS Code.
            
            # 4. Output converters para leer datos VARCHAR que puedan tener encoding mixto
            try:
                def fix_latin1_to_utf8(value):
                    """Fix para caracteres corruptos: Latin-1 bytes que son realmente UTF-8"""
                    if isinstance(value, str):
                        try:
                            # Si viene como string, intentar re-decodificar como Latin-1 y luego UTF-8
                            return value.encode('latin-1').decode('utf-8')
                        except (UnicodeEncodeError, UnicodeDecodeError):
                            # Si falla, devolver el valor original
                            return value
                    elif isinstance(value, bytes):
                        try:
                            return value.decode('utf-8')
                        except UnicodeDecodeError:
                            return value.decode('latin-1', errors='replace')
                    return value
                
                # Aplicar fix a datos varchar/char que vienen corruptos
                conn.add_output_converter(pyodbc.SQL_CHAR, fix_latin1_to_utf8)
                conn.add_output_converter(pyodbc.SQL_VARCHAR, fix_latin1_to_utf8)
                
                logging.info(f"✅ Configurados output converters para fix Unicode en lectura")
            except Exception as e:
                logging.warning(f"⚠️ No se pudieron configurar output converters: {e}")
                
            logging.info(f"✅ Conexión creada con codificación MEJORADA para LECTURA: Latin1→UTF8")
            
        elif encoding_strategy == "latin-1":
            conn.setdecoding(pyodbc.SQL_CHAR, encoding='latin-1')
            conn.setdecoding(pyodbc.SQL_WCHAR, encoding='latin-1')
            logging.info(f"⚠️  Conexión creada con codificación: Latin-1")
            
        elif encoding_strategy == "permissive":
            # Estrategia permisiva - dejar que el driver maneje
            logging.info(f"🔧 Conexión creada con codificación: Driver defaults (permissive)")
            
        conn.autocommit = True
        return conn, encoding_strategy
        
    except Exception as e:
        logging.error(f"Error al crear conexión con {encoding_strategy}: {e}")
        raise

def safe_fetchall_with_retry(cursor, server, database, token, query):
    """Función auxiliar para hacer fetchall con re-intento de conexiones"""
    try:
        rows = cursor.fetchall()
        
        # VALIDACIÓN CRÍTICA: Verificar que se obtuvieron datos si hay estructura
        if cursor.description and len(cursor.description) > 0:
            expected_columns = len(cursor.description)
            logging.info(f"✓ Estructura detectada: {expected_columns} columnas")
            
            if rows is None:
                raise ValueError("CRITICAL ERROR: cursor.fetchall() retornó None cuando debería haber datos")
            
            row_count = len(rows)
            logging.info(f"✓ Datos obtenidos: {row_count} filas")
            
            # Validar cada fila tiene el número correcto de columnas
            for i, row in enumerate(rows):
                if row is None:
                    raise ValueError(f"CRITICAL ERROR: Fila {i+1} es None - datos corruptos")
                
                actual_columns = len(row) if row else 0
                if actual_columns != expected_columns:
                    raise ValueError(
                        f"CRITICAL ERROR: Fila {i+1} tiene {actual_columns} columnas, "
                        f"esperaba {expected_columns} - datos inconsistentes"
                    )
            
            logging.info(f"✅ VALIDACIÓN EXITOSA: {row_count} filas × {expected_columns} columnas")
        else:
            logging.info("✓ Consulta sin resultados (esperado para DML)")
            
        return rows
        
    except UnicodeDecodeError as e:
        logging.warning(f"🔄 Error UTF-8 en datos: {str(e)}")
        logging.info("🔄 Recuperando datos con codificación alternativa...")
        
        # NO cerrar cursor actual - mantenerlo activo para procesamiento posterior
        # En su lugar, crear nueva conexión para recuperar datos
        
        recovery_success = False
        recovered_rows = None
        
        try:
            # STRATEGY 2: Nueva conexión con Latin-1
            new_conn, strategy = create_connection_with_encoding(server, database, token, "latin-1")
            new_cursor = new_conn.cursor()
            
            # Re-ejecutar la consulta (forzar transformación por cambio de encoding)
            unicode_query, fue_modificado, num_trans = ensure_unicode_query(query)
            if fue_modificado:
                logging.info(f"🔄 [RETRY Latin-1] Query modificado: {num_trans} transformaciones Unicode (encoding original no era compatible)")
            new_cursor.execute(unicode_query)
            
            # Obtener datos con nueva conexión
            rows = new_cursor.fetchall()
            
            # Procesar datos para convertir caracteres especiales
            if rows and len(rows) > 0:
                processed_rows = []
                for row in rows:
                    processed_row = []
                    for value in row:
                        if isinstance(value, str):
                            # Convertir caracteres especiales de Latin-1 a UTF-8
                            try:
                                processed_value = value.encode('latin-1').decode('windows-1252', errors='replace')
                            except:
                                processed_value = value.encode('utf-8', errors='replace').decode('utf-8')
                            processed_row.append(processed_value)
                        else:
                            processed_row.append(value)
                    processed_rows.append(tuple(processed_row))
                
                logging.info(f"✅ RECUPERACIÓN EXITOSA con Latin-1: {len(processed_rows)} filas")
                
                # Copiar descripción para mantener compatibilidad
                cursor.description = new_cursor.description
                recovered_rows = processed_rows
                recovery_success = True
                
                # NO cerrar nuevas conexiones - se necesitarán para el procesamiento
                
                return processed_rows
            else:
                # Cerrar conexión y continuar
                try:
                    new_cursor.close()
                    new_conn.close()
                except:
                    pass
                return rows
                
        except Exception as retry_error:
            logging.warning(f"🔄 Latin-1 también falló: {retry_error}")
            logging.info("🔄 Intentando modo permisivo...")
            
            try:
                # STRATEGY 3: Conexión permisiva
                perm_conn, strategy = create_connection_with_encoding(server, database, token, "permissive")
                perm_cursor = perm_conn.cursor()
                
                # Re-ejecutar la consulta (forzar transformación por cambio de encoding)
                unicode_query, fue_modificado, num_trans = ensure_unicode_query(query)
                if fue_modificado:
                    logging.info(f"🔄 [RETRY Permissive] Query modificado: {num_trans} transformaciones Unicode (encoding original no era compatible)")
                perm_cursor.execute(unicode_query)
                
                # Usar fetchall con manejo de errores más permisivo
                try:
                    rows = perm_cursor.fetchall()
                    
                    # Limpiar cualquier carácter problemático
                    if rows and len(rows) > 0:
                        safe_rows = []
                        for row in rows:
                            safe_row = []
                            for value in row:
                                if isinstance(value, str):
                                    # Reemplazar caracteres problemáticos
                                    clean_value = value.encode('utf-8', errors='replace').decode('utf-8')
                                    safe_row.append(clean_value)
                                else:
                                    safe_row.append(value)
                            safe_rows.append(tuple(safe_row))
                        
                        logging.info(f"✅ RECUPERACIÓN PERMISIVA exitosa: {len(safe_rows)} filas")
                        
                        # NO intentar modificar cursor original - puede causar readonly error
                        if not hasattr(cursor, 'description') or cursor.description is None:
                            try:
                                cursor.description = perm_cursor.description
                            except:
                                logging.warning("⚠️ No se pudo copiar descripción del cursor permisivo")
                        
                        # Cerrar conexión permisiva
                        try:
                            perm_cursor.close()
                            perm_conn.close()
                        except:
                            pass
                        
                        return safe_rows
                    else:
                        # Cerrar conexión permisiva
                        try:
                            perm_cursor.close()
                            perm_conn.close()
                        except:
                            pass
                        return rows
                        
                except Exception as perm_error:
                    error_msg = (
                        f"TODOS LOS MÉTODOS DE RECUPERACIÓN FALLARON. "
                        f"UTF-8: {str(e)} | Latin-1: {str(retry_error)} | Permisivo: {str(perm_error)}. "
                        f"Los datos pueden contener caracteres no soportados por Python/ODBC."
                    )
                    logging.error(error_msg)
                    raise ValueError(error_msg)
                    
            except Exception as final_error:
                error_msg = (
                    f"FATAL: No se pudo establecer ninguna conexión funcional. "
                    f"Error final: {str(final_error)}"
                )
                logging.error(error_msg)
                raise ValueError(error_msg)
                
    except Exception as e:
        error_msg = f"CRITICAL FETCHALL ERROR: {str(e)} - NO SE PUEDEN GARANTIZAR DATOS COMPLETOS"
        logging.error(error_msg)
        raise ValueError(error_msg)

def simple_fetchall_with_recovery(cursor, server, database, token, query):
    """Versión simplificada que retorna una tupla (rows, columns) para evitar readonly errors"""
    try:
        rows = cursor.fetchall()
        
        # Validación básica
        if cursor.description and len(cursor.description) > 0:
            logging.info(f"✓ Datos obtenidos exitosamente: {len(rows)} filas")
            columns = [col[0] for col in cursor.description]
            return rows, columns
            
        return rows, None
        
    except UnicodeDecodeError as e:
        logging.warning(f"🔄 Error UTF-8 detectado: {str(e)}")
        logging.info(f"🔄 Recuperando con codificación Latin-1...")
        
        try:
            # Nueva conexión con Latin-1
            new_conn, _ = create_connection_with_encoding(server, database, token, "latin-1")
            new_cursor = new_conn.cursor()
            
            # Re-ejecutar consulta (forzar transformación por cambio de encoding)
            unicode_query, fue_modificado, num_trans = ensure_unicode_query(query)
            if fue_modificado:
                logging.info(f"🔄 [MULTISELECT Retry] Query modificado: {num_trans} transformaciones Unicode (encoding original no era compatible)")
            new_cursor.execute(unicode_query)
            
            # Obtener datos
            raw_rows = new_cursor.fetchall()
            
            # Obtener información de columnas de la nueva conexión
            columns = [col[0] for col in new_cursor.description] if new_cursor.description else None
            
            # Procesar caracteres especiales
            clean_rows = []
            for row in raw_rows:
                clean_row = []
                for value in row:
                    if isinstance(value, str):
                        try:
                            clean_value = value.encode('latin-1').decode('windows-1252', errors='replace')
                        except:
                            clean_value = value.encode('utf-8', errors='replace').decode('utf-8')
                        clean_row.append(clean_value)
                    else:
                        clean_row.append(value)
                clean_rows.append(tuple(clean_row))
            
            # Cerrar conexión de recuperación
            new_cursor.close()
            new_conn.close()
            
            logging.info(f"✅ RECUPERACIÓN EXITOSA: {len(clean_rows)} filas")
            return clean_rows, columns
            
        except Exception as recovery_error:
            logging.error(f"FATAL: Error en recuperación: {recovery_error}")
            raise ValueError(f"No se pudo recuperar datos con ninguna codificación: {str(e)} | {str(recovery_error)}")
    
    except Exception as e:
        logging.error(f"FATAL: Error inesperado en fetchall: {str(e)}")
        raise ValueError(f"Error crítico al obtener datos: {str(e)}")

# Scope de Azure SQL para el token de acceso.
SQL_SCOPE = "https://database.windows.net/.default"

# Modos de autenticación aceptados en PLANEXECUTOR_AUTH / parámetro auth_mode:
#   auto    — prueba cli, luego navegador (MFA), luego device code.
#   cli     — solo Azure CLI (comportamiento histórico; `az login` ya pide MFA).
#   browser — solo login interactivo en el navegador (MFA incluido).
#   device  — solo device code (MFA en equipos sin navegador local / SSH).
_AUTH_MODES = ("auto", "cli", "browser", "device")


def _token_from_az_cli():
    """Token vía Azure CLI (ruta histórica). Requiere `az login` previo."""
    import subprocess, json as _json, shutil, os
    from collections import namedtuple

    # Buscar az explícitamente — AzureCliCredential puede fallar si bash no tiene
    # /opt/homebrew/bin en PATH (ocurre cuando el script se lanza desde bash sin .zshrc)
    az_path = shutil.which('az')
    if not az_path:
        candidates = ['/opt/homebrew/bin/az', '/usr/local/bin/az', '/usr/bin/az']
        if os.name == 'nt':  # Rutas típicas de Azure CLI en Windows
            program_files = [os.environ.get('ProgramFiles', r'C:\Program Files'),
                             os.environ.get('ProgramFiles(x86)', r'C:\Program Files (x86)')]
            candidates += [os.path.join(pf, 'Microsoft SDKs', 'Azure', 'CLI2', 'wbin', 'az.cmd')
                           for pf in program_files]
            candidates += ['az.cmd']
        for candidate in candidates:
            if os.path.isfile(candidate):
                az_path = candidate
                break
    if not az_path:
        raise Exception("No se encontró 'az' CLI. Instale Azure CLI y asegúrese de que esté en PATH.")

    try:
        result = subprocess.run(
            [az_path, 'account', 'get-access-token', '--resource', 'https://database.windows.net/'],
            capture_output=True, text=True, timeout=60
        )
    except subprocess.TimeoutExpired:
        raise Exception("az account get-access-token no respondió en 60 s (¿sesión de Azure CLI colgada? cierre sesión con `az logout` y repita `az login`).")
    if result.returncode != 0:
        raise Exception(f"az account get-access-token falló: {result.stderr.strip()}")

    token_str = _json.loads(result.stdout)['accessToken']
    # Retornar namedtuple compatible con token[0] usado en build_connection_string
    AccessToken = namedtuple('AccessToken', ['token', 'expires_on'])
    return AccessToken(token=token_str, expires_on=0)


def _token_cache_options():
    """Caché persistente de tokens (cifrada por SO) para no pedir MFA en cada
    ejecución, como el SSMS. Requiere `msal-extensions` (requirements.txt);
    sin él, cae a caché en memoria (pide login cada vez) con un aviso."""
    try:
        import msal_extensions  # noqa: F401
        from azure.identity import TokenCachePersistenceOptions
        return TokenCachePersistenceOptions()
    except Exception as e:  # noqa: BLE001
        logging.warning(f"⚠️ Sin caché persistente de tokens ({e}); cada ejecución pedirá login.")
        return None


def _interactive_credential_kwargs(tenant_id=None):
    kwargs = {"tenant_id": tenant_id} if tenant_id else {}
    cache = _token_cache_options()
    if cache is not None:
        kwargs["cache_persistence_options"] = cache
    return kwargs


def _token_from_browser(tenant_id=None):
    """Token vía login interactivo en el navegador (soporta MFA)."""
    credential = InteractiveBrowserCredential(**_interactive_credential_kwargs(tenant_id))
    return credential.get_token(SQL_SCOPE)


def _token_from_device_code(tenant_id=None):
    """Token vía device code https://microsoft.com/devicelogin (soporta MFA,
    pensado para equipos sin navegador local o sesiones SSH)."""
    credential = DeviceCodeCredential(**_interactive_credential_kwargs(tenant_id))
    return credential.get_token(SQL_SCOPE)


def get_database_token(auth_mode=None, tenant_id=None):
    """Obtiene un token de acceso para Azure SQL probando cada método en orden.

    Sin cambios para quien ya usa `az login`: el modo CLI se intenta primero.
    Si la CLI falta o la sesión expiró, cae a login interactivo con MFA
    (navegador y, como último recurso, device code), sin instalar nada extra:
    todo viaja en la dependencia `azure-identity` existente.

    auth_mode / PLANEXECUTOR_AUTH: auto (defecto), cli, browser o device.
    tenant_id / PLANEXECUTOR_TENANT_ID: fija el tenant de Entra ID (opcional).
    """
    import os

    mode = (auth_mode or os.environ.get("PLANEXECUTOR_AUTH", "auto")).strip().lower()
    if mode not in _AUTH_MODES:
        raise ValueError(
            f"Modo de autenticación '{mode}' no válido. Use uno de: {', '.join(_AUTH_MODES)}."
        )
    tenant = tenant_id or os.environ.get("PLANEXECUTOR_TENANT_ID") or None

    chain = []
    if mode in ("auto", "cli"):
        chain.append(("Azure CLI (`az login`)", _token_from_az_cli))
    if mode in ("auto", "browser"):
        chain.append(("navegador (login interactivo con MFA)",
                      lambda: _token_from_browser(tenant)))
    if mode in ("auto", "device"):
        chain.append(("device code (https://microsoft.com/devicelogin, con MFA)",
                      lambda: _token_from_device_code(tenant)))

    errors = []
    for name, step in chain:
        try:
            token = step()
            logging.info(f"🔑 Token obtenido vía {name}.")
            return token
        except Exception as e:  # noqa: BLE001 — cada método documenta su fallo y se sigue
            errors.append(f"{name}: {e}")
            logging.warning(f"⚠️ Autenticación vía {name} falló ({e}); probando siguiente método...")

    detail = " | ".join(errors)
    raise Exception(
        "No se pudo obtener token de Azure SQL con ningún método MFA. "
        f"Modo '{mode}'. Detalle: {detail}"
    )


def build_connection_string(server, database, token):
    tokenb = bytes(token[0], "UTF-8")
    exptoken = b''.join(bytes({i}) + bytes(1) for i in tokenb)
    tokenstruct = struct.pack("=i", len(exptoken)) + exptoken
    # Connection string con modo Unicode nativo (igual que SSMS/VS Code)
    # Sin AutoTranslate=No: el driver usa SQLExecDirectW (Unicode), no modifica los strings del SQL
    # TrustServerCertificate=Yes: para conexiones Azure más robustas
    # Driver configurable por entorno para Windows/otras variantes instaladas
    driver = os.environ.get("SQL_ODBC_DRIVER", "ODBC Driver 18 for SQL Server")
    conn_string = f"Driver={{{driver}}};SERVER={server};DATABASE={database};TrustServerCertificate=Yes;"
    return conn_string, {1256: tokenstruct}  # 1256 is SQL_COPT_SS_ACCESS_TOKEN


def test_connection(server, database, auth_mode=None, tenant_id=None, timeout=15):
    """Prueba la conexión a Azure SQL con la misma cadena/token que las ejecuciones.

    Conecta, ejecuta `SELECT @@VERSION` y `SELECT 'ok'`, y retorna
    dict(server=..., database=..., version=..., prueba=...).
    Ante cualquier fallo (token, driver, red, login) relanza la excepción
    con el detalle original para mostrarlo al usuario.
    """
    print("  [1/3] Obteniendo token de Azure...", flush=True)
    token = get_database_token(auth_mode=auth_mode, tenant_id=tenant_id)
    print("  [2/3] Conectando a %s / %s ..." % (server, database), flush=True)
    conn_string, attrs_before = build_connection_string(server, database, token)
    conn = pyodbc.connect(conn_string, attrs_before=attrs_before, timeout=timeout)
    try:
        print("  [3/3] Ejecutando SELECT @@VERSION y SELECT 'ok' ...", flush=True)
        cur = conn.cursor()
        cur.execute("SELECT @@VERSION")
        row = cur.fetchone()
        version = row[0] if row else "?"
        cur.execute("SELECT 'ok'")
        okrow = cur.fetchone()
        prueba = okrow[0] if okrow else "?"
    finally:
        conn.close()
    return {"server": server, "database": database, "version": version, "prueba": prueba}


def _derive_exec_output_name(query):
    """
    Deriva un nombre de archivo para comandos EXEC/EXECUTE/SP_*/XP_*/DBCC que no
    tienen cláusula FROM (ej: EXEC sp_helpindex 'tabla'). Retorna None si el
    query no corresponde a este tipo de comando, para no afectar otros casos.
    """
    stripped = query.strip()
    if not re.match(r'^\s*(EXEC|EXECUTE|SP_|XP_|DBCC)\b', stripped, re.IGNORECASE):
        return None

    # Quitar EXEC/EXECUTE inicial si existe para llegar al nombre del comando
    without_exec = re.sub(r'^\s*(EXEC|EXECUTE)\s+', '', stripped, flags=re.IGNORECASE)

    match = re.match(r'^\[?([A-Za-z0-9_\.]+)\]?', without_exec)
    if not match:
        return None
    command_name = match.group(1).replace('.', '_')

    # Buscar el primer parámetro entre comillas simples (nombre de objeto habitual)
    param_match = re.search(r"'([^']+)'", without_exec[match.end():])
    if param_match:
        param = re.sub(r'[<>:"/\\|?*.\s]', '_', param_match.group(1))
        param = re.sub(r'_+', '_', param).strip('_')
        if param:
            return f"{command_name}-{param}"

    return command_name


def _process_select_export(rows, column_names, sql_file, query, file_out_name, result_dir, extension=None):
    """Función auxiliar para procesar y exportar datos SELECT validados"""
    
    # Usar extensión personalizada si se proporciona, sino usar csv por defecto
    file_extension = extension if extension else 'csv'
    
    # Solo mostrar registros si es relevante
    if len(rows) > 0:
        print(f"{len(rows)} registros → {file_extension.upper()}")
    logging.info(f"({len(rows)}row(s) affected)")

    if not file_out_name:
        base = ''.join(os.path.basename(sql_file).split('.')[:-1])
        if 'FROM' in query.upper():
            from_parts = query.upper().split('FROM')
            if len(from_parts) > 1 and len(from_parts[1].split()) > 0:
                file_out_name = base + "-" + from_parts[1].split()[0]
            else:
                file_out_name = base + "-query"
        else:
            # Comandos EXEC/EXECUTE/SP_*/XP_*/DBCC no tienen FROM pero sí retornan
            # resultados (ej: EXEC sp_helpindex 'tabla'). Derivar nombre en vez de fallar.
            exec_name = _derive_exec_output_name(query)
            if exec_name:
                file_out_name = base + "-" + exec_name
            else:
                # Un SELECT ya ejecutado con filas no debe morir por el nombre
                # del archivo: default + aviso con evidencia (antes era FATAL y
                # forzaba el loop de reintentos del menú). El '--Nombre:X'
                # sigue disponible para fijarlo explícitamente.
                file_out_name = base + "-query"
                logging.warning(
                    "⚠️ Sin FROM ni EXEC reconocible para derivar tabla; "
                    f"se usa '{file_out_name}'. Query: {query[:120]!r}. "
                    "Fije el nombre con '--Nombre:MiArchivo' antes de la consulta si lo necesita."
                )
    
    # Crear DataFrame usando las columnas recuperadas
    df = pd.DataFrame.from_records(rows, columns=column_names)
    
    # VALIDACIÓN FINAL ANTES DE EXPORTAR
    if len(rows) == 0:
        logging.warning("⚠️ Consulta ejecutada sin errores pero 0 filas retornadas")
    
    # Validar integridad del DataFrame antes de exportar
    if len(df) != len(rows):
        raise ValueError(
            f"CRITICAL DATAFRAME ERROR: DataFrame tiene {len(df)} filas, "
            f"pero se obtuvieron {len(rows)} filas del cursor. Datos inconsistentes."
        )
    
    if len(df.columns) != len(column_names):
        raise ValueError(
            f"CRITICAL DATAFRAME ERROR: DataFrame tiene {len(df.columns)} columnas, "
            f"pero se definieron {len(column_names)} columnas. Estructura inconsistente."
        )
    
    # Generar nombre único de archivo para evitar sobrescritura
    filename, filepath = generate_unique_filename(result_dir, file_out_name, file_extension)
    
    try:
        if file_extension.lower() == 'csv':
            df.to_csv(filepath, index=False, encoding='utf-8')
            
            # VALIDACIÓN POST-ESCRITURA: Verificar que el archivo se escribió correctamente
            if not os.path.exists(filepath):
                raise ValueError(f"CRITICAL FILE ERROR: Archivo {filepath} no fue creado")
            
            file_size = os.path.getsize(filepath)
            if file_size == 0:
                raise ValueError(f"CRITICAL FILE ERROR: Archivo {filepath} está vacío")
            
            # Verificar contenido leyendo el archivo 
            try:
                verification_df = pd.read_csv(filepath, encoding='utf-8')
                if len(verification_df) != len(df):
                    raise ValueError(
                        f"CRITICAL VERIFICATION ERROR: Archivo tiene {len(verification_df)} filas, "
                        f"esperaba {len(df)} filas"
                    )
                logging.info(f"✅ ARCHIVO VERIFICADO: {len(verification_df)} filas escritas correctamente")
            except Exception as verify_error:
                raise ValueError(f"CRITICAL VERIFICATION ERROR: No se pudo verificar archivo: {verify_error}")

        elif file_extension.lower() == 'sql':
            # Para extensión .sql, escribir el contenido tal como viene de la consulta
            with open(filepath, 'w', encoding='utf-8') as f:
                # Si hay solo una columna y una fila, escribir directamente el contenido
                if len(df.columns) == 1 and len(df) == 1:
                    content = df.iloc[0, 0]
                    content_str = str(content) if content is not None else ''
                    f.write(content_str)
                    
                    # Validar que se escribió correctamente
                    if content is not None and len(content_str) == 0:
                        raise ValueError("CRITICAL SQL WRITE ERROR: Contenido existe pero string está vacío")
                        
                else:
                    # Si hay múltiples columnas o filas, escribir como texto plano separado por tabs
                    for _, row in df.iterrows():
                        row_values = []
                        for value in row:
                            if pd.isna(value):
                                row_values.append('NULL')
                            else:
                                row_values.append(str(value))
                        f.write('\t'.join(row_values) + '\n')
                        
            # Verificar archivo SQL
            if os.path.getsize(filepath) == 0 and len(df) > 0:
                raise ValueError(f"CRITICAL SQL FILE ERROR: Archivo SQL está vacío pero había {len(df)} filas")
                
        else:
            # Para otras extensiones, usar formato CSV pero con la extensión especificada
            df.to_csv(filepath, index=False, encoding='utf-8')
            
            # Validación similar para otros formatos
            if os.path.getsize(filepath) == 0 and len(df) > 0:
                raise ValueError(f"CRITICAL FILE ERROR: Archivo {file_extension} está vacío pero había {len(df)} filas")
                
    except Exception as write_error:
        error_msg = f"CRITICAL WRITE ERROR al crear {filepath}: {str(write_error)}"
        logging.error(error_msg)
        raise ValueError(error_msg)
        
    logging.info(f"Exportado: {filepath}")
    return file_out_name


def setup_logging(sql_file, result_dir):
    log_filename = os.path.join(result_dir, f"{'.'.join(os.path.basename(sql_file).split('.')[:-1])}.log")
    captured_print("- Log Filename: ", log_filename)
    
    # Obtener el logger raíz
    logger = logging.getLogger()
    
    # Eliminar todos los manejadores previos
    if logger.hasHandlers():
        logger.handlers.clear()
    
    # Crear un nuevo manejador de archivo
    file_handler = logging.FileHandler(log_filename)
    file_handler.setLevel(logging.INFO)
    
    # Crear un formateador y agregarlo al manejador
    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    file_handler.setFormatter(formatter)
    
    # Agregar el manejador al logger
    logger.addHandler(file_handler)
    
    # Asegurarse de que el logger esté configurado para el nivel INFO
    logger.setLevel(logging.INFO)
    
    # Registrar el mensaje inicial
    logger.info(f"Origen del archivo SQL: {sql_file}\n")


def create_result_directory(result_dir):
    if not os.path.exists(result_dir):
        os.makedirs(result_dir)
    return result_dir

def message_handler(cursor):
    # Verificar y manejar mensajes antes de avanzar al siguiente conjunto de resultados
    if cursor.messages:
        for message in cursor.messages:
            logging.info(f"SQL Server Message: {message}")
            print(f"SQL Server Message: {message}")

    # Avanzar al siguiente conjunto de resultados y manejar mensajes
    while cursor.nextset():
        if cursor.messages:
            for message in cursor.messages:
                logging.info(f"SQL Server Message: {message}")
                print(f"SQL Server Message: {message}")

def ensure_unicode_query(query):
    """
    Asegura que las consultas SQL con caracteres especiales usen Unicode correctamente.
    Estrategia NCHAR robusta para máxima compatibilidad con pyodbc + SQL Server:
    1. Excluir comentarios SQL
    2. Excluir aliases de columna ('nombre' =, 'nombre'\t=, etc.)
    3. Solo transformar strings que realmente contienen caracteres Unicode
    4. Usar NCHAR(código) explícito para cada carácter Unicode
    
    Returns:
        tuple: (query_transformado, fue_modificado, num_transformaciones)
            - query_transformado: El query SQL resultante
            - fue_modificado: True si se aplicaron transformaciones, False si no
            - num_transformaciones: Número de strings transformados
    """
    import re
    
    # Contador de transformaciones realizadas
    transformations_count = [0]
    
    # PASO 1: Remover comentarios temporalmente para evitar transformarlos
    comments_map = {}
    comment_counter = [0]
    
    def preserve_comment(match):
        placeholder = f"__COMMENT_{comment_counter[0]}__"
        comments_map[placeholder] = match.group(0)
        comment_counter[0] += 1
        return placeholder
    
    # Preservar comentarios de bloque PRIMERO (/* ... */) para evitar que
    # los -- dentro del bloque sean capturados individualmente
    query_no_comments = re.sub(r'/\*.*?\*/', preserve_comment, query, flags=re.DOTALL)
    
    # Preservar comentarios de línea (-- hasta fin de línea) DESPUÉS
    query_no_comments = re.sub(r'--[^\r\n]*', preserve_comment, query_no_comments)
    
    # PASO 2: Pattern mejorado para strings entre comillas simples
    # Excluye:
    # - Strings ya con prefijo N
    # - Aliases de columna: 'nombre' seguido de = (con cualquier espacio/tab)
    # - Identificadores en contextos específicos
    pattern = r"(?<!N)'([^']*)'(?!\s*=)"
    
    def convert_to_nchar_concat(match):
        content = match.group(1)      # contenido sin comillas
        full_string = match.group(0)  # string completo con comillas
        
        # PASO 3: Verificar si contiene caracteres Unicode
        try:
            content.encode('ascii')
            # Es ASCII puro - no transformar
            return full_string
        except UnicodeEncodeError:
            # Contiene Unicode - usar estrategia NCHAR explícita
            transformations_count[0] += 1
            
            # Convertir cada carácter a NCHAR(código) cuando sea necesario
            nchar_parts = []
            for char in content:
                try:
                    char.encode('ascii')
                    # ASCII: usar literal
                    if char == "'":
                        nchar_parts.append("''''")  # Escape single quote
                    else:
                        nchar_parts.append(char)
                except UnicodeEncodeError:
                    # Unicode: usar NCHAR(código)
                    nchar_parts.append(f"NCHAR({ord(char)})")
            
            # Si toda la cadena es ASCII (no debería pasar), fallback seguro
            if all(part and not part.startswith('NCHAR(') for part in nchar_parts):
                return f"N'{content}'"
            
            # Construir concatenación NCHAR para caracteres Unicode
            if len(nchar_parts) == 1:
                return nchar_parts[0]
            else:
                # Agrupar caracteres ASCII consecutivos para eficiencia
                grouped_parts = []
                current_ascii = ""
                
                for part in nchar_parts:
                    if part.startswith('NCHAR('):
                        if current_ascii:
                            grouped_parts.append(f"'{current_ascii}'")
                            current_ascii = ""
                        grouped_parts.append(part)
                    else:
                        current_ascii += part
                
                if current_ascii:
                    grouped_parts.append(f"'{current_ascii}'")
                
                return " + ".join(grouped_parts)
    
    # Aplicar transformación
    result = re.sub(pattern, convert_to_nchar_concat, query_no_comments)
    
    # PASO 4: Restaurar comentarios
    for placeholder, original_comment in comments_map.items():
        result = result.replace(placeholder, original_comment)
    
    # Determinar si hubo modificaciones reales
    # Usar el contador de transformaciones como fuente de verdad
    fue_modificado = (transformations_count[0] > 0)
    
    return result, fue_modificado, transformations_count[0]


def format_duration_hms(seconds):
    """Formatea una duración en segundos como H:M:S.ffff (X.X ms)"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = seconds % 60
    ms = seconds * 1000
    return f"{hours}:{minutes}:{secs:.4f} ({ms:.1f} ms)"


def execute_query(cursor, query, file_encoding='utf-8'):
    """
    Ejecuta un query SQL con manejo inteligente de Unicode.
    
    Args:
        cursor: El cursor de pyodbc para ejecutar el query
        query: El query SQL a ejecutar
        file_encoding: El encoding detectado del archivo SQL (default: 'utf-8')
    
    Returns:
        float: Tiempo de ejecución en segundos
    """
    import sys
    start_time = time.time()
    
    # Modo Unicode nativo: Python 3 str es Unicode, pyodbc usa SQLExecDirectW automáticamente.
    # El query llega a SQL Server IDÉNTICO al archivo .sql original (igual que SSMS y VS Code).
    # No se modifica ningún string del script original.
    logging.info(f"ℹ️  Archivo con encoding {file_encoding} - enviando en modo Unicode nativo (SQLExecDirectW, sin transformaciones)")
    print(f"✓ Unicode: Modo nativo SQLExecDirectW - script original sin modificaciones")
    
    cursor.execute(query)
    
    # Capturar mensajes inmediatamente después de la ejecución
    if cursor.messages:
        for message in cursor.messages:
            # Extraer solo el texto del mensaje
            if len(message) >= 2:
                message_text = message[1] if len(message) > 1 else str(message)
                if message_text and message_text.strip():
                    logging.info(f"SQL Server Message: {message}")
                    print(f"📤 {message_text}")
                    sys.stdout.flush()

    end_time = time.time()
    execution_time = end_time - start_time

    # El rowcount se registra en el handler específico (handle_non_select_query,
    # handle_multiselect_query) que conoce el contexto. No se registra aquí porque
    # cursor.rowcount sólo refleja la ÚLTIMA sentencia del batch, lo que sería engañoso
    # para bloques BEGIN...END con múltiples DML (p.ej. "1 row(s) affected" para 4 ops).
    return execution_time


def handle_select_query_with_retry(cursor, sql_file, query, file_out_name, result_dir, extension=None, server=None, database=None, token=None):
    try:
        # VALIDACIÓN ESTRICTA: Verificar estructura de la consulta
        if not cursor.description:
            raise ValueError(
                "FATAL ERROR: Consulta ejecutada sin estructura de columnas. "
                "Posiblemente no es SELECT o falló la ejecución."
            )
        
        expected_columns = len(cursor.description)
        column_names = [col[0] for col in cursor.description]
        
        logging.info(f"🔍 VALIDANDO SELECT: {expected_columns} columnas esperadas")
        logging.info(f"🔍 Columnas: {', '.join(column_names)}")
        
        # Obtener datos con validación estricta Y re-intento
        rows, recovered_columns = simple_fetchall_with_recovery(cursor, server, database, token, query)
        
        # Si se recuperaron las columnas, usar esas; sino usar las del cursor original
        if recovered_columns:
            column_names = recovered_columns
        else:
            column_names = [col[0] for col in cursor.description] if cursor.description else []
        
        # VALIDACIÓN ADICIONAL POST-FETCH
        if rows is None:
            raise ValueError(
                "FATAL ERROR: Datos son None después de fetchall exitoso. "
                "Estado inconsistente del cursor."
            )
            
        # Verificar orden y consistencia de datos para consultas con ORDER BY
        if 'ORDER BY' in query.upper() and len(rows) > 0:
            logging.info("🔍 Validando ORDER BY...")
            
            # Para consulta de TablaIndice, verificar continuidad si es posible
            if 'TablaIndice' in query and 'IdTablaIndice' in column_names:
                id_column_index = column_names.index('IdTablaIndice')
                ids = [row[id_column_index] for row in rows if row[id_column_index] is not None]
                
                if len(ids) != len(rows):
                    raise ValueError(
                        f"FATAL ERROR: {len(rows) - len(ids)} filas con IdTablaIndice NULL. "
                        f"Datos corruptos o incompletos."
                    )
                
                sorted_ids = sorted(ids)
                if ids != sorted_ids:
                    logging.warning(
                        f"⚠️ ORDEN INCORRECTO: IDs no están ordenados correctamente. "
                        f"Esperado orden ascendente según ORDER BY"
                    )
                
                logging.info(f"✅ Rango de IDs: {min(ids)} - {max(ids)} ({len(ids)} registros)")
                
                # DETECTAR GAPS EN LA SECUENCIA
                if len(ids) > 1:
                    gaps = []
                    for i in range(min(ids), max(ids) + 1):
                        if i not in ids:
                            gaps.append(i)
                    
                    if gaps:
                        logging.warning(f"⚠️ GAPS DETECTADOS: IDs faltantes: {gaps}")
                        logging.warning(f"⚠️ Esto podría indicar filtros WHERE implícitos o datos borrados")
        
        logging.info(f"✅ SELECT VALIDADO: {len(rows)} filas × {len(column_names)} columnas")
        
        # Procesar y exportar datos
        return _process_select_export(rows, column_names, sql_file, query, file_out_name, result_dir, extension)
        
    except Exception as e:
        error_msg = f"FATAL SELECT ERROR: {str(e)}" 
        logging.error(error_msg)
        logging.error("🚨 NO SE PUEDE CONTINUAR - DATOS NO CONFIABLES")
        raise ValueError(error_msg)


def extract_sp_name(query):
    # Regular expression to match the OBJECT_ID pattern
    pattern = r"OBJECT_ID\('\[.*?\]\.\[(.*?)\]'\)"
    match = re.search(pattern, query)
    if match:
        return match.group(1)
    
    pattern = r"OBJECT_ID\('([^']+)'\)"
    match = re.search(pattern, query)
    if match:
        return match.group(1)
    
    # Si no hay OBJECT_ID, intentar extraer nombre de SP_HELP
    sp_help_pattern = r"SP_HELP\s+['\"]([^'\"]+)['\"]"
    match = re.search(sp_help_pattern, query, re.IGNORECASE)
    if match:
        sp_name = match.group(1).replace('.', '_').replace('[', '').replace(']', '')
        return sp_name
    
    # Por defecto, retornar un nombre genérico
    return 'definition'

def handle_definition_query(cursor, sql_file, query, file_out_name, result_dir, extension=None, server=None, database=None, token=None):
    try:
        rows, recovered_columns = simple_fetchall_with_recovery(cursor, server, database, token, query)
        
        # Si se recuperaron las columnas, usar esas; sino usar las del cursor original
        if recovered_columns:
            columns = recovered_columns
        else:
            columns = [col[0] for col in cursor.description] if cursor.description else []
    except Exception as e:
        # Si no se pueden obtener resultados, probablemente no es una consulta de definición válida
        raise ValueError(f"No se pueden obtener resultados - posiblemente no es una consulta de definición válida. Error: {str(e)}")

    # Usar extensión personalizada si se proporciona, sino usar sql por defecto para definiciones
    file_extension = extension if extension else 'sql'

    # Solo mostrar si es relevante
    if len(rows) > 0:
        print(f"{len(rows)} definiciones → {file_extension.upper()}")
    logging.info(f"({len(rows)} row(s) affected)")

    # Verificar que tengamos resultados antes de procesar
    if len(rows) == 0:
        raise ValueError("No se encontraron definiciones en la consulta - posiblemente no es una consulta de definición válida")

    if not file_out_name:
        file_out_name = ''.join(os.path.basename(sql_file).split('.')[:-1]) + "-" + extract_sp_name(query)

    # Asumiendo que la definición está en la primera fila y columna
    definition = rows[0][0]
    
    # Manejar caso donde definition es None
    if definition is None:
        definition = ""
    else:
        definition = str(definition)  # Asegurar que es string
    
    # Generar nombre único de archivo para evitar sobrescritura
    filename, filepath = generate_unique_filename(result_dir, file_out_name, file_extension)
    
    with open(filepath, 'w') as file:
        file.write(definition)
    
    logging.info(f"Exportado: {filepath}")
    return file_out_name

def extraer_nombres_resultados(sql_text):
    """
    Pre-escanea el texto SQL buscando comentarios --Nombre: y los mapea al
    índice (1-based) del resultado SELECT al que pertenecen.

    Lógica:
      - Divide por ';' igual que el resto del código.
      - Para cada bloque, si contiene 'Nombre:', guarda el nombre como pendiente.
      - Si el bloque (sin comentarios) comienza con SELECT, asigna el nombre
        pendiente a ese resultado y lo resetea.

    Returns:
        dict: {select_index (int, 1-based): nombre (str)}
    """
    nombres = {}
    pending_nombre = None
    select_counter = 1

    statements = [s.strip() for s in re.split(r';\s*', sql_text) if s.strip()]

    for stmt in statements:
        # Detectar --Nombre: en este bloque (puede estar en un PRINT o comentario previo)
        if 'Nombre:' in stmt:
            try:
                parts = stmt.split('Nombre:')
                if len(parts) > 1:
                    candidate = parts[1].split()[0].replace(':', '').strip()
                    if candidate:
                        pending_nombre = candidate
            except Exception:
                pass

        # Eliminar comentarios de línea para ver si el bloque es un SELECT
        stmt_no_comments = re.sub(r'--[^\n]*', '', stmt).strip()
        first_word = stmt_no_comments.split()[0].upper() if stmt_no_comments.split() else ''

        if first_word == 'SELECT':
            if pending_nombre:
                nombres[select_counter] = pending_nombre
                pending_nombre = None
            select_counter += 1

    return nombres

def extract_sp_help_object_name(statement):
    """Extrae el nombre del objeto del comando SP_HELP/SP_TABLES, etc."""
    # SP_HELP 'tabla_name' → tabla_name
    # SP_HELP 'schema.tabla_name' → schema_tabla_name
    pattern = r"SP_HELP\s+['\"]?([^'\"]+)['\"]?"
    match = re.search(pattern, statement, re.IGNORECASE)
    if match:
        obj_name = match.group(1).strip()
        # Limpiar caracteres inválidos para nombre de carpeta (incluye puntos y espacios)
        obj_name = re.sub(r'[<>:"/\\|?*.\s]', '_', obj_name)
        obj_name = re.sub(r'_+', '_', obj_name)  # Eliminar guiones bajos duplicados
        return obj_name.strip('_')  # Remover guiones al inicio/fin
    return None

def handle_multiselect_query(cursor, sql_file, query, file_out_name, result_dir, extension=None, server=None, database=None, token=None, nombres_resultados=None, query_line_number=None):
    """
    Maneja consultas que pueden generar múltiples conjuntos de resultados.
    SIEMPRE divide por GO y ejecuta cada batch por separado (como SSMS).
    Exporta cada resultado SELECT a archivos separados.
    
    ⚠️ NOTA: Si contiene comandos SP_HELP/DBCC/XP_*, crea carpetas separadas por comando.
    """
    file_extension = extension if extension else 'csv'
    exported_files = []
    
    # PASO 1: DIVIDIR POR GO (como hace SSMS)
    # Esto es SIEMPRE necesario para ejecutar batch por batch
    statements_split = [s.strip() for s in re.split(r'\bGO\b', query, flags=re.IGNORECASE) if s.strip()]
    
    logging.info(f"🔍 Dividiendo por GO: {len(statements_split)} batches detectados")
    
    # PASO 2: DETECTAR SI HAY MÚLTIPLE SP_HELP (para crear carpetas)
    sp_commands_pattern = r'\b(SP_HELP|SP_TABLES|SP_COLUMNS|SP_PROCEDURES|SP_DATABASES|XP_)\b'
    sp_statements = [s for s in statements_split if re.search(sp_commands_pattern, s, re.IGNORECASE)]
    has_multiple_sp = len(sp_statements) > 1
    
    if has_multiple_sp:
        # Ejecutar cada comando SP_HELP por separado, cada uno en su propia carpeta
        logging.info(f"🔍 Detectados {len(statements_split)} comandos SP_*/DBCC - ejecutando por separado")
        
        select_counter = 1
        for idx, statement in enumerate(statements_split, 1):
            if not statement.strip():
                continue
            
            # Crear carpeta específica para cada comando SP_HELP
            obj_name = extract_sp_help_object_name(statement)
            if obj_name:
                script_folder = f"SP_HELP_{obj_name}"
            else:
                script_folder = f"Script_Split_{idx}"
            
            cmd_result_dir = os.path.join(result_dir, script_folder)
            os.makedirs(cmd_result_dir, exist_ok=True)
            
            logging.info(f"├─ Ejecutando comando {idx}/{len(statements_split)}: {statement[:50]}...")
            logging.info(f"   📁 Carpeta: {script_folder}/")
            
            try:
                # Crear nuevo cursor para cada comando para evitar conflictos
                new_cursor = cursor.connection.cursor()
                cmd_exec_start = time.time()
                new_cursor.execute(statement)
                cmd_exec_time = time.time() - cmd_exec_start
                cmd_duration_str = format_duration_hms(cmd_exec_time)
                
                # Procesar resultados
                while True:
                    try:
                        if new_cursor.description:  # Hay columnas = hay resultado SELECT
                            try:
                                rows, recovered_columns = simple_fetchall_with_recovery(new_cursor, server, database, token, statement)
                                columns = recovered_columns if recovered_columns else [col[0] for col in new_cursor.description]
                            except Exception as fetch_error:
                                logging.error(f"Error al obtener datos del comando {idx}: {fetch_error}")
                                columns = [col[0] for col in new_cursor.description]
                                rows = []
                            
                            logging.info(f"└─ SELECT #{select_counter}: {len(columns)} columnas, {len(rows)} filas, duration: {cmd_duration_str}")
                            captured_print(f"    📊 SELECT #{select_counter}: {len(columns)} columnas, {len(rows)} filas, duration: {cmd_duration_str}")
                            
                            if len(columns) > 0:
                                # Generar nombre único para cada resultado
                                base_name = file_out_name if file_out_name else ''.join(os.path.basename(sql_file).split('.')[:-1])
                                base_name_with_counter = f"{base_name}-result{select_counter:02d}"
                                
                                unique_filename, filepath = generate_unique_filename(cmd_result_dir, base_name_with_counter, file_extension)
                                
                                # Crear DataFrame y exportar
                                df = pd.DataFrame.from_records(rows, columns=columns)
                                
                                if file_extension.lower() == 'csv':
                                    df.to_csv(filepath, index=False, encoding='utf-8')
                                else:
                                    df.to_csv(filepath, index=False, encoding='utf-8')
                                
                                exported_files.append(filepath)
                                
                                if len(rows) > 0:
                                    captured_print(f"        ✅ Exportado → {unique_filename} ({len(rows)} registros)")
                                    logging.info(f"SELECT #{select_counter} exported: {filepath}")
                                else:
                                    captured_print(f"        ✅ Exportado → {unique_filename} (solo cabeceras)")
                                    logging.info(f"SELECT #{select_counter} exported: {filepath} (headers only)")
                            
                            select_counter += 1
                        
                        # Avanzar al siguiente resultado
                        if not new_cursor.nextset():
                            break
                    
                    except Exception as e:
                        logging.info(f"Fin de result sets para comando {idx}: {str(e)}")
                        break
                
                new_cursor.close()
                
            except Exception as e:
                logging.error(f"Error ejecutando comando {idx}: {e}")
                captured_print(f"    ❌ Error en comando {idx}: {str(e)}")
                continue
        
        return exported_files
    
    # PASO 3: EJECUTAR CADA BATCH POR SEPARADO (como SSMS)
    # Esto aplicaaun para scripts sin múltiple SP_HELP
    select_counter = 1
    operation_counter = 1
    batch_number = 1
    
    for statement in statements_split:
        if not statement.strip():
            continue
        
        # Determinar carpeta de resultado
        if has_multiple_sp:
            obj_name = extract_sp_help_object_name(statement)
            if obj_name:
                script_folder = f"SP_HELP_{obj_name}"
            else:
                script_folder = f"Script_Split_{batch_number}"
            result_folder = os.path.join(result_dir, script_folder)
            os.makedirs(result_folder, exist_ok=True)
        else:
            result_folder = result_dir
        
        # Log del batch
        logging.info(f"├─ BATCH #{batch_number}/{len(statements_split)}: {statement[:70]}...")
        captured_print(f"  ├─ Batch #{batch_number}: {statement[:50]}...")
        
        try:
            # Crear nuevo cursor para cada batch
            batch_cursor = cursor.connection.cursor()
            batch_exec_start = time.time()
            batch_cursor.execute(statement)
            batch_exec_time = time.time() - batch_exec_start
            batch_duration_str = format_duration_hms(batch_exec_time)
            
            # Procesar resultados de este batch
            while True:
                try:
                    if batch_cursor.description:  # Hay columnas = SELECT
                        try:
                            rows, recovered_columns = simple_fetchall_with_recovery(batch_cursor, server, database, token, statement)
                            columns = recovered_columns if recovered_columns else [col[0] for col in batch_cursor.description]
                        except Exception as fetch_error:
                            logging.error(f"Error fetching data from batch {batch_number}: {fetch_error}")
                            columns = [col[0] for col in batch_cursor.description]
                            rows = []
                        
                        logging.info(f"    └─ SELECT #{select_counter}: {len(columns)} cols, {len(rows)} rows, duration: {batch_duration_str}")
                        captured_print(f"    └─ SELECT #{select_counter}: {len(columns)} cols, {len(rows)} rows, duration: {batch_duration_str}")
                        
                        if len(columns) > 0:
                            base_name = file_out_name if file_out_name else ''.join(os.path.basename(sql_file).split('.')[:-1])
                            if nombres_resultados and select_counter in nombres_resultados:
                                custom_name = nombres_resultados[select_counter]
                                base_name_with_counter = f"{base_name}-{custom_name}"
                            else:
                                base_name_with_counter = f"{base_name}-result{select_counter:02d}"
                            
                            unique_filename, filepath = generate_unique_filename(result_folder, base_name_with_counter, file_extension)
                            df = pd.DataFrame.from_records(rows, columns=columns)
                            
                            if file_extension.lower() == 'csv':
                                df.to_csv(filepath, index=False, encoding='utf-8')
                            else:
                                df.to_csv(filepath, index=False, encoding='utf-8')
                            
                            exported_files.append(filepath)
                            captured_print(f"        ✅ {unique_filename} ({len(rows)} rows)")
                            logging.info(f"        ✅ Exported: {unique_filename}")
                        
                        select_counter += 1
                    else:
                        # DML operation
                        rows_affected = batch_cursor.rowcount
                        if rows_affected == -1:
                            captured_print(f"    └─ ✅ Command OK, duration: {batch_duration_str}")
                            logging.info(f"    └─ DML Operation #{operation_counter}: Command executed, duration: {batch_duration_str}")
                        else:
                            captured_print(f"    └─ {rows_affected} rows affected, duration: {batch_duration_str}")
                            logging.info(f"    └─ DML Operation #{operation_counter}: {rows_affected} rows, duration: {batch_duration_str}")
                        operation_counter += 1
                    
                    # Process messages
                    if batch_cursor.messages:
                        for message in batch_cursor.messages:
                            captured_print(f"      💬 {message}")
                            logging.info(f"      Message: {message}")
                        batch_cursor.messages.clear()
                    
                    if not batch_cursor.nextset():
                        break
                except Exception as e:
                    logging.info(f"    End of result sets for batch {batch_number}")
                    break
            
            batch_cursor.close()
            
        except Exception as e:
            logging.error(f"    ❌ Error in batch {batch_number}: {e}")
            captured_print(f"    ❌ Error: {str(e)[:80]}")
        
        batch_number += 1
    
    return exported_files

def handle_non_select_query(cursor, sql_file, file_out_name, execution_time, result_dir, query=""):
    """
    Maneja queries que no retornan resultados (UPDATE, INSERT, DELETE, etc.)
    """
    # NO hacer commit aquí cuando se usan múltiples queries - se hará al final
    # cursor.commit()

    # Determinar el tipo de operación PRIMERO para decidir cómo drenar los result sets
    operation_type = "Comando"
    if query.strip():
        first_word = query.strip().split()[0].upper()
        if first_word in ['UPDATE', 'INSERT', 'DELETE', 'MERGE']:
            operation_type = f"Operación {first_word}"
        elif first_word == 'SELECT' and _is_select_into(query):
            operation_type = "Operación SELECT INTO"
        elif first_word in ['CREATE', 'DROP', 'ALTER']:
            operation_type = f"DDL {first_word}"
        elif first_word in ['EXEC', 'EXECUTE']:
            operation_type = "Procedimiento"
        elif first_word == 'BEGIN':
            operation_type = "Bloque BEGIN"

    if operation_type == "Bloque BEGIN":
        # Para bloques BEGIN (multi-statement batch), iteramos cada result set
        # individualmente para capturar el rowcount de CADA sentencia DML,
        # igual que hace handle_multiselect_query para scripts tipo mix.
        dml_operations = []
        op_counter = 1
        while True:
            current_rc = cursor.rowcount
            # Capturar mensajes del servidor en este result set
            try:
                if cursor.messages:
                    for msg in cursor.messages:
                        logging.info(f"SQL Server Message: {msg}")
                    cursor.messages.clear()
            except Exception:
                pass
            # Registrar rowcount de esta operación
            if current_rc > 0:
                logging.info(f"└─ DML Operation #{op_counter}: {current_rc} rows affected")
                dml_operations.append(current_rc)
            elif current_rc == 0:
                logging.info(f"└─ DML Operation #{op_counter}: 0 rows affected")
                dml_operations.append(0)
            else:  # -1: comando ejecutado sin conteo (DDL, etc.)
                logging.info(f"└─ DML Operation #{op_counter}: Command executed")
                dml_operations.append(0)
            op_counter += 1
            try:
                if not cursor.nextset():
                    break
            except Exception:
                break

        total_rows = sum(dml_operations)
        total_ops = len(dml_operations)
        log_message = f"Bloque BEGIN: {total_ops} operación(es), {total_rows} fila(s) afectadas\nTiempo: {execution_time:.2f}s"
        logging.info(f"Bloque BEGIN completado: {total_ops} operación(es), {total_rows} fila(s) afectadas en total")
        print(f"✓ ", end="")

    else:
        # Para DML simple (UPDATE, INSERT, etc.): capturar rowcount ANTES de drenar
        # message_handler llama cursor.nextset() en loop, lo que resetea cursor.rowcount a -1
        rowcount_before = cursor.rowcount
        try:
            message_handler(cursor)
        except Exception as e:
            logging.error(f"Error handling messages: {e}")

        if rowcount_before == -1:
            log_message = f"{operation_type} completado en {execution_time:.2f}s"
            logging.info(f"{operation_type} ejecutado exitosamente")
            print(f"✓ ", end="")
        else:
            log_message = f"{operation_type}: {rowcount_before} filas afectadas\nTiempo: {execution_time:.2f}s"
            logging.info(f"{operation_type}: {rowcount_before} filas afectadas")
            print(f"{rowcount_before} filas → ", end="")

    if file_out_name:
        filename = os.path.join(result_dir, f"{file_out_name}-{datetime.now().strftime(DATE_FORMAT)}.log")
        with open(filename, 'w') as log_file:
            log_file.write(f"Origen del archivo SQL: {sql_file}\n")
            log_file.write(log_message)
    else:
        logging.info(log_message)


def _extraer_texto_plan_xml(cursor):
    """Extrae el XML devuelto por SET SHOWPLAN_XML ON (una sola fila/columna)."""
    try:
        row = cursor.fetchone()
        if row:
            return row[0]
    except Exception:
        pass
    return None


def capturar_plan_estadisticas(server, database, sql_file, result_dir, split_semicolon,
                                capturar_plan=False, capturar_estadisticas=False,
                                tipo_detectado=None):
    """
    Captura, en una conexión propia y AISLADA de la ejecución real del script,
    el plan de ejecución estimado y/o las estadísticas de IO/tiempo, para apoyar
    tareas de optimización de consultas. Es 100% adicional: si falla algo aquí,
    solo se registra una advertencia y la ejecución normal del plan NO se ve afectada.

    - Plan (SET SHOWPLAN_XML ON): NO ejecuta las consultas, SQL Server solo devuelve
      el plan. Por eso es seguro para cualquier tipo de script (SELECT, DML, DDL).
    - Estadísticas (SET STATISTICS IO/TIME ON): SÍ requieren ejecutar el batch de
      nuevo, por lo que solo se activan para tipos de solo lectura ('select' /
      'multiselect'), evitando así duplicar efectos secundarios de DML/DDL.
    """
    if not capturar_plan and not capturar_estadisticas:
        return

    file_out_name = ''.join(os.path.basename(sql_file).split('.')[:-1]) or "script"

    try:
        queries_with_lines = read_sql_file(sql_file, split_semicolon)
        queries = [q for q, _ in queries_with_lines if q.strip()]
    except Exception as e:
        logging.warning(f"⚠️ No se pudo leer '{sql_file}' para capturar plan/estadísticas: {e}")
        return

    if not queries:
        return

    try:
        token = get_database_token()
    except Exception as e:
        logging.warning(f"⚠️ No se pudo obtener token para capturar plan/estadísticas: {e}")
        return

    # --- PLAN DE EJECUCIÓN ESTIMADO (no ejecuta las consultas, seguro para cualquier tipo) ---
    if capturar_plan:
        try:
            plan_conn, _ = create_connection_with_encoding(server, database, token, "utf-8")
            plan_cursor = plan_conn.cursor()
            plan_cursor.execute("SET SHOWPLAN_XML ON")
            planes_xml = []
            for query in queries:
                try:
                    plan_cursor.execute(query)
                    xml_plan = _extraer_texto_plan_xml(plan_cursor)
                    if xml_plan:
                        planes_xml.append(xml_plan)
                    while plan_cursor.nextset():
                        pass
                except Exception as e_plan:
                    logging.warning(f"⚠️ No se pudo obtener plan estimado de una consulta en {file_out_name}: {e_plan}")
            plan_conn.close()

            if planes_xml:
                plan_dir = os.path.join(result_dir, "Plan")
                create_result_directory(plan_dir)
                plan_path = os.path.join(plan_dir, f"{file_out_name}_Plan.sqlplan")
                with open(plan_path, 'w', encoding='utf-8') as f:
                    f.write("\n".join(planes_xml))
                captured_print(f"📈 Plan de ejecución guardado: {os.path.relpath(plan_path, result_dir)}")
                logging.info(f"Plan de ejecución (estimado) guardado en {plan_path}")
        except Exception as e:
            logging.warning(f"⚠️ No se pudo capturar el plan de ejecución de '{sql_file}': {e}")
            captured_print(f"⚠️  No se pudo capturar el plan de ejecución: {e}")

    # --- ESTADÍSTICAS DE IO / TIEMPO (requiere ejecutar; solo para queries de solo lectura) ---
    if capturar_estadisticas:
        if tipo_detectado not in ('select', 'multiselect'):
            captured_print(f"ℹ️  Estadísticas omitidas para '{file_out_name}' (tipo '{tipo_detectado}' puede tener efectos secundarios)")
            logging.info(f"Estadísticas omitidas para {file_out_name}: tipo detectado '{tipo_detectado}' no es de solo lectura")
            return
        try:
            stats_conn, _ = create_connection_with_encoding(server, database, token, "utf-8")
            stats_cursor = stats_conn.cursor()
            stats_cursor.execute("SET STATISTICS IO ON")
            stats_cursor.execute("SET STATISTICS TIME ON")

            mensajes = []
            for idx, query in enumerate(queries, 1):
                try:
                    stats_cursor.execute(query)
                    if stats_cursor.messages:
                        mensajes.append(f"--- Consulta {idx} ---")
                        mensajes.extend(str(m[1]) for m in stats_cursor.messages)
                    while stats_cursor.nextset():
                        if stats_cursor.messages:
                            mensajes.extend(str(m[1]) for m in stats_cursor.messages)
                except Exception as e_stats:
                    mensajes.append(f"--- Consulta {idx}: ERROR al capturar estadísticas: {e_stats} ---")

            stats_conn.close()

            if mensajes:
                stats_dir = os.path.join(result_dir, "Estadisticas")
                create_result_directory(stats_dir)
                stats_path = os.path.join(stats_dir, f"{file_out_name}_Estadisticas.txt")
                with open(stats_path, 'w', encoding='utf-8') as f:
                    f.write("\n".join(mensajes))
                captured_print(f"📊 Estadísticas de ejecución guardadas: {os.path.relpath(stats_path, result_dir)}")
                logging.info(f"Estadísticas IO/TIME guardadas en {stats_path}")
        except Exception as e:
            logging.warning(f"⚠️ No se pudieron capturar estadísticas de '{sql_file}': {e}")
            captured_print(f"⚠️  No se pudieron capturar estadísticas: {e}")


def sql_execute(server, database, sql_file, split_semicolon, tipo_query_select, result_dir="Result", extension=None):
    """
    Ejecuta una consulta SQL en el servidor especificado.

    Args:
        server (str): La dirección del servidor SQL.
        database (str): El nombre de la base de datos.
        sql_file (str): La ruta al archivo SQL que contiene las consultas.
        split_semicolon (bool): Indica si las consultas deben dividirse por punto y coma.
        tipo_query_select (str): Tipo de consulta: 'true'/'select', 'false'/'non_select', 'definition', 'multiselect', 'mix', 'auto', o None.
                                - 'true'/'select': Fuerza tratamiento como SELECT (exporta datos)
                                - 'false'/'non_select': Fuerza tratamiento como no-SELECT (no exporta)
                                - 'definition': Fuerza tratamiento como consulta de definición (exporta definición)
                                - 'multiselect': Maneja múltiples SELECTs en una consulta (exporta cada resultado)
                                - 'mix': Maneja scripts mixtos SELECT + DELETE/UPDATE/INSERT
                                - 'auto': Detecta automáticamente el tipo de consulta
                                - None: Usa detección automática
        result_dir (str): Directorio donde guardar los resultados.
        extension (str): Extensión personalizada para archivos de exportación.

    Returns:
        int: Código de salida (0=éxito total, 1=éxito parcial, 2=error total)
    """
    # Marca de tiempo inicial para medir la duración total de la ejecución del script
    script_start_time = time.time()

    # Solo mostrar mensaje de conexión simple
    print(f"🔄 ", end="")

    # *** MEJORA: Detectar tipo de script ANTES de dividir las consultas ***
    if tipo_query_select == 'auto' or tipo_query_select is None:
        # Leer el archivo completo para detectar el tipo
        full_content = read_file_with_encoding_detection(sql_file)
        
        detected_type = auto_detect_query_type(full_content)
        logging.info(f"Auto-detección de script completo: {detected_type}")
        
        # Si el tipo detectado es 'mix' o 'multiselect', usar ese tipo para todo el script
        if detected_type in ['mix', 'multiselect']:
            tipo_query_select = detected_type
        else:
            # Para otros tipos, usar detección individual por query
            tipo_query_select = 'auto'

    # Detectar el encoding del archivo SQL una sola vez
    file_encoding = detect_file_encoding(sql_file)
    captured_print(f"📁 Encoding: {file_encoding}")
    logging.info(f"📄 Encoding del archivo SQL: {file_encoding}")
    
    # Leer queries con información de línea
    queries_with_lines = read_sql_file(sql_file, split_semicolon)
    # Desempacar tuplas (query, line_number)
    queries = [q for q, _ in queries_with_lines]
    query_lines = {i: line_num for i, (_, line_num) in enumerate(queries_with_lines)}
    
    token = get_database_token()

    # Crear directorio y configurar logging ANTES de intentar la conexión
    # para que cualquier error de conexión quede registrado en el log
    create_result_directory(result_dir)
    setup_logging(sql_file, result_dir)
    
    # CREAR CONEXIÓN CON ESTRATEGIA INICIAL
    try:
        conn, encoding_strategy = create_connection_with_encoding(server, database, token, "utf-8")
        logging.info(f"🔗 Conexión establecida con estrategia: {encoding_strategy}")
    except Exception as e:
        # Si el error es 28000 (Login failed / token expirado), reintentar con token fresco
        error_str = str(e)
        if '28000' in error_str or 'token-identified principal' in error_str or 'Login failed' in error_str:
            logging.warning(f"⚠️  Token expirado o inválido, obteniendo token fresco y reintentando...")
            try:
                token = get_database_token()
                conn, encoding_strategy = create_connection_with_encoding(server, database, token, "utf-8")
                logging.info(f"🔗 Conexión reestablecida con token fresco: {encoding_strategy}")
            except Exception as e2:
                logging.error(f"Error al establecer conexión inicial (reintento con token fresco): {e2}")
                raise
        else:
            logging.error(f"Error al establecer conexión inicial: {e}")
            raise
    
    cursor = conn.cursor()
    
    # Configurar SET options requeridas para ALTER/CREATE PROCEDURE (como hace SSMS)
    try:
        cursor.execute("SET ANSI_NULLS ON")
        cursor.execute("SET QUOTED_IDENTIFIER ON")
        cursor.execute("SET ARITHABORT ON")
        
        # CONFIGURACIONES ADICIONALES PARA UNICODE (como VS Code/SSMS)
        cursor.execute("SET CONCAT_NULL_YIELDS_NULL ON")  # Manejo correcto de NULL en concatenación
        cursor.execute("SET NUMERIC_ROUNDABORT OFF")      # Compatibilidad con cálculos
        cursor.execute("SET ANSI_PADDING ON")            # Preservar espacios en strings
        cursor.execute("SET ANSI_WARNINGS ON")           # Mostrar warnings relevantes
        
        # CRÍTICO para Unicode: Configurar collation temporal si es necesario
        try:
            cursor.execute("SET LANGUAGE 'us_english'")  # Usar configuración estándar
        except:
            pass  # No crítico si falla
            
        logging.info("✅ SET options configuradas (ANSI_NULLS, QUOTED_IDENTIFIER, ARITHABORT + Unicode options)")
    except Exception as e:
        logging.warning(f"⚠️ No se pudieron configurar SET options: {e}")
    
    # Configurar cursor para capturar mejor los mensajes  
    cursor.fast_executemany = False

    logging.info(f"Conectando al servidor {server} y a la base de datos {database} usando el archivo {sql_file}")
    logging.info(f"Dividir consultas por ';': {split_semicolon}")
    logging.info(f"Tipo de consulta: {tipo_query_select}")
    
    total_queries = len([q for q in queries if q.strip()])  # Solo contar queries no vacías
    successful_queries = 0
    failed_queries = 0

    print(f"✅ ", end="")
    search_value = "Nombre:"
    query_counter = 0
    
    # *** MEJORA: Si ya se detectó mix/multiselect, dejar que handle_multiselect_query maneje todo ***
    if tipo_query_select in ['mix', 'multiselect']:
        # Para scripts mix/multiselect:
        # - read_sql_file() dividió por GO si los había, devolvió lista de queries
        # - Ahora reconstructuimos con GO para que handle_multiselect_query pueda dividir nuevamente
        # - handle_multiselect_query dividirá por GO y ejecutará cada batch por separado
        #   (esto iguala el comportamiento de SSMS: detectar GO, dividir, ejecutar batch a batch)
        
        query_counter = 1
        logging.info("-" * 80)
        logging.info(f"Procesando script tipo {tipo_query_select} ({len(queries)} batches detectados):")
        
        query_success = True
        execution_time = 0
        
        # Reconstruir query con GO (handle_multiselect_query lo dividirá de nuevo)
        full_query = '\nGO\n'.join([q for q in queries if q.strip()])
        
        logging.info(f"Queries: {len(queries)} batches reunidos con GO")
        
        # Extraer nombres personalizados antes de procesar
        file_out_name = ''.join(os.path.basename(sql_file).split('.')[:-1])
        nombres_resultados = extraer_nombres_resultados(full_query)
        if nombres_resultados:
            logging.info(f"Nombres personalizados detectados: {nombres_resultados}")
        
        try:
            if tipo_query_select == 'mix':
                captured_print(f"🔄 Procesando script mix (SELECT + operaciones DML)...")
                # Para scripts con múltiples comandos, usar el número de línea del primer comando
                first_line_number = query_lines.get(0, 1) if query_lines else 1
                exported_files = handle_multiselect_query(cursor, sql_file, full_query, file_out_name, result_dir, extension, nombres_resultados=nombres_resultados, query_line_number=first_line_number)
                if exported_files:
                    captured_print(f"✓ Script mix completado: {len(exported_files)} archivos CSV exportados + operaciones DML ejecutadas")
                    logging.info(f"Sql Result: Ok - Mix script: {len(exported_files)} files exported + DML operations executed")
                else:
                    captured_print("✓ Script mix completado: solo operaciones DML ejecutadas (0 archivos exportados)")
                    logging.info("Sql Result: Ok - Mix script: DML operations executed, no exports (0 rows returned from SELECTs)")
            else:  # multiselect
                captured_print(f"🔄 Procesando script multiselect...")
                first_line_number = query_lines.get(0, 1) if query_lines else 1
                exported_files = handle_multiselect_query(cursor, sql_file, full_query, file_out_name, result_dir, extension, nombres_resultados=nombres_resultados, query_line_number=first_line_number)
                if exported_files:
                    captured_print(f"✓ Multiselect completado: {len(exported_files)} archivos exportados")
                    logging.info(f"Sql Result: Ok - Multiselect: {len(exported_files)} files exported")
                else:
                    captured_print("✓ Multiselect completado: sin resultados para exportar")
                    logging.info("Sql Result: Ok - Multiselect: no results to export")
            
            successful_queries = total_queries
            
        except Exception as e:
            tb = traceback.format_exc()
            line_number = "desconocido"
            try:
                tb_lines = tb.splitlines()
                if len(tb_lines) >= 3:
                    line_info = tb_lines[-3].split(",")
                    if len(line_info) > 1:
                        line_parts = line_info[1].strip().split()
                        if len(line_parts) > 1:
                            line_number = line_parts[1]
            except:
                pass
            
            error_type = "SCRIPT MIX" if tipo_query_select == 'mix' else "MULTISELECT"
            print(f"❌ Error {error_type} (línea {line_number}): {str(e)}")
            logging.info(f"Sql Result: Error ({tipo_query_select} script) en la línea {line_number}: {e}")
            failed_queries = total_queries
        
    else:
        # Para otros tipos, ejecutar query por query (lógica original)
        for query_idx, query in enumerate(queries):
            if query.strip():  # Ignorar consultas vacías
                # Obtener el número de línea de la query original
                query_line_number = query_lines.get(query_idx, 1)
                
                query_counter += 1
                
                logging.info("-" * 80)
                
                # Log de la consulta que se va a ejecutar
                query_preview = query.strip()
                if len(query_preview) > 200:
                    # Mostrar los primeros 200 caracteres + "..."
                    query_preview = query_preview[:200] + "..."
                logging.info(f"Ejecutando consulta #{query_counter} (línea {query_line_number}):")
                logging.info(f"SQL: {query_preview}")
                
                query_success = True  # Flag para rastrear el éxito completo de la consulta
                execution_time = 0
                
                try:
                    execution_time = execute_query(cursor, query, file_encoding)
                    logging.info(f"Execution Result: Executed")
                except Exception as e:
                    # Obtener la información del traceback
                    tb = traceback.format_exc()
                    # Extraer el número de línea del error con validación
                    line_number = "desconocido"
                    try:
                        tb_lines = tb.splitlines()
                        if len(tb_lines) >= 3:
                            line_info = tb_lines[-3].split(",")
                            if len(line_info) > 1:
                                line_parts = line_info[1].strip().split()
                                if len(line_parts) > 1:
                                    line_number = line_parts[1]
                    except:
                        pass
                    
                    print(f"❌ Error (línea {line_number}): {str(e)}")
                    
                    logging.error(f"Error executing query: {query}\nException en la línea {line_number}: {e}\nTraceback:\n{tb}")
                    query_success = False
                    failed_queries += 1
                    continue
                
                # IMPORTANTE: Si el query ejecutado no devolvió columnas (ej: PRINT, DBCC)
                # drenar result sets/mensajes del batch antes de recrear cursor.
                # Esto permite capturar todos los PRINT del bloque (no solo el primero).
                if cursor.description is None:
                    logging.info(f"📋 Query sin estructura de columnas (ej: PRINT/DBCC) - creando nuevo cursor para siguiente query")
                    try:
                        handle_non_select_query(cursor, sql_file, '', execution_time, result_dir, query)
                        logging.info(f"Sql Result: Ok")
                    except Exception as e:
                        tb = traceback.format_exc()
                        line_number = "desconocido"
                        try:
                            tb_lines = tb.splitlines()
                            if len(tb_lines) >= 3:
                                line_info = tb_lines[-3].split(",")
                                if len(line_info) > 1:
                                    line_parts = line_info[1].strip().split()
                                    if len(line_parts) > 1:
                                        line_number = line_parts[1]
                        except:
                            pass

                        print(f"❌ Error NON_SELECT (línea {line_number}): {str(e)}")
                        logging.info(f"Sql Result: Error (non_select query) en la línea {line_number}: {e}")
                        query_success = False
                        failed_queries += 1
                    try:
                        cursor.close()
                    except:
                        pass
                    cursor = conn.cursor()
                    if query_success:
                        successful_queries += 1
                    query_counter += 1
                    continue
                    
                file_out_name = ''
                if search_value in query:
                    try:
                        split_parts = query.split(search_value)
                        if len(split_parts) > 1 and len(split_parts[1].split()) > 0:
                            file_out_name = ''.join(os.path.basename(sql_file).split('.')[:-1]) + "-" + split_parts[1].split()[0].replace(':', '')
                        else:
                            file_out_name = ''.join(os.path.basename(sql_file).split('.')[:-1]) + "-output"
                    except:
                        file_out_name = ''.join(os.path.basename(sql_file).split('.')[:-1]) + "-output"

                query_type = select_query(tipo_query_select, query)
                
                # Solo mostrar el tipo si es relevante (no es la configuración esperada)
                logging.info(f"Query Tipo: {query_type} ({'detectado automáticamente' if tipo_query_select == 'auto' or tipo_query_select is None else 'especificado manualmente'})")

                # VERIFICACIÓN CRÍTICA: Si el query no devuelve columnas (ej: PRINT, DBCC sin SELECT)
                # saltar el procesamiento de resultados
                if query_type == 'select' and cursor.description is None:
                    logging.info(f"⚠️  Query es SELECT pero no devuelve columnas (ej: PRINT, DBCC). Saltando procesamiento.")
                    query_success = True
                    successful_queries += 1
                    query_counter += 1
                    continue
                
                if query_type == 'select':
                    logging.info(file_out_name)
                    try:
                        file_out_name = handle_select_query_with_retry(cursor, sql_file, query, file_out_name, result_dir, extension, server, database, token)
                        logging.info(f"Sql Result: Ok")
                    except Exception as e:
                        tb = traceback.format_exc()
                        line_number = "desconocido"
                        try:
                            tb_lines = tb.splitlines()
                            if len(tb_lines) >= 3:
                                line_info = tb_lines[-3].split(",")
                                if len(line_info) > 1:
                                    line_parts = line_info[1].strip().split()
                                    if len(line_parts) > 1:
                                        line_number = line_parts[1]
                        except:
                            pass
                        
                        print(f"❌ Error SELECT (línea {line_number}): {str(e)}")
                        
                        logging.info(f"Sql Result: Error (select query) en la línea {line_number}: {e}")
                        query_success = False
                        
                elif query_type == 'multiselect':
                    logging.info(file_out_name)
                    try:
                        exported_files = handle_multiselect_query(cursor, sql_file, query, file_out_name, result_dir, extension, query_line_number=query_line_number)
                        if exported_files:
                            captured_print(f"✓ {len(exported_files)} archivos exportados")
                            logging.info(f"Sql Result: Ok - {len(exported_files)} files exported")
                        else:
                            print("✓ Sin resultados para exportar")
                            logging.info("Sql Result: Ok - No results to export")
                    except Exception as e:
                        tb = traceback.format_exc()
                        line_number = "desconocido"
                        try:
                            tb_lines = tb.splitlines()
                            if len(tb_lines) >= 3:
                                line_info = tb_lines[-3].split(",")
                                if len(line_info) > 1:
                                    line_parts = line_info[1].strip().split()
                                    if len(line_parts) > 1:
                                        line_number = line_parts[1]
                        except:
                            pass
                        
                        print(f"❌ Error MULTISELECT (línea {line_number}): {str(e)}")
                        
                        logging.info(f"Sql Result: Error (multiselect query) en la línea {line_number}: {e}")
                        query_success = False
                        
                elif query_type == 'mix':
                    logging.info(file_out_name)
                    try:
                        exported_files = handle_multiselect_query(cursor, sql_file, query, file_out_name, result_dir, extension, query_line_number=query_line_number)
                        if exported_files:
                            captured_print(f"✓ Script mix: {len(exported_files)} archivos exportados + operaciones ejecutadas")
                            logging.info(f"Sql Result: Ok - Mix script: {len(exported_files)} files exported + operations executed")
                        else:
                            print("✓ Script mix: operaciones ejecutadas correctamente")
                            logging.info("Sql Result: Ok - Mix script: operations executed successfully")
                    except Exception as e:
                        tb = traceback.format_exc()
                        line_number = "desconocido"
                        try:
                            tb_lines = tb.splitlines()
                            if len(tb_lines) >= 3:
                                line_info = tb_lines[-3].split(",")
                                if len(line_info) > 1:
                                    line_parts = line_info[1].strip().split()
                                    if len(line_parts) > 1:
                                        line_number = line_parts[1]
                        except:
                            pass
                        
                        print(f"❌ Error SCRIPT MIX (línea {line_number}): {str(e)}")
                        
                        logging.info(f"Sql Result: Error (mix script) en la línea {line_number}: {e}")
                        query_success = False
                        
                elif query_type == 'definition':
                    logging.info(file_out_name)
                    try:
                        file_out_name = handle_definition_query(cursor, sql_file, query, file_out_name, result_dir, extension, server, database, token)
                        logging.info(f"Sql Result: Ok")
                    except Exception as e:
                        tb = traceback.format_exc()
                        line_number = "desconocido"
                        try:
                            tb_lines = tb.splitlines()
                            if len(tb_lines) >= 3:
                                line_info = tb_lines[-3].split(",")
                                if len(line_info) > 1:
                                    line_parts = line_info[1].strip().split()
                                    if len(line_parts) > 1:
                                        line_number = line_parts[1]
                        except:
                            pass
                        
                        print(f"❌ Error DEFINITION (línea {line_number}): {str(e)}")
                        
                        logging.info(f"Sql Result: Error (definition query) en la línea {line_number}: {e}")
                        query_success = False
                        
                else:
                    try:
                        handle_non_select_query(cursor, sql_file, file_out_name, execution_time, result_dir, query)
                        logging.info(f"Sql Result: Ok")
                        print("OK")
                    except Exception as e:
                        tb = traceback.format_exc()
                        line_number = "desconocido"
                        try:
                            tb_lines = tb.splitlines()
                            if len(tb_lines) >= 3:
                                line_info = tb_lines[-3].split(",")
                                if len(line_info) > 1:
                                    line_parts = line_info[1].strip().split()
                                    if len(line_parts) > 1:
                                        line_number = line_parts[1]
                        except:
                            pass
                        
                        print(f"❌ Error NON-SELECT (línea {line_number}): {str(e)}")
                        
                        logging.info(f"Sql Result: Error (non select query) en la línea {line_number}: {e}")
                        query_success = False
                    logging.info(file_out_name)

                # Contar la consulta como exitosa o fallida basado en el resultado completo
                if query_success:
                    successful_queries += 1
                else:
                    failed_queries += 1
                    
                logging.info(f"Comando completado en {execution_time:.2f} segundos.")

    # Hacer commit de todas las transacciones al final
    try:
        cursor.commit()
        total_duration_str = format_duration_hms(time.time() - script_start_time)
        logging.info(f"Transacción completada exitosamente, Duración total: {total_duration_str}")
    except Exception as e:
        logging.error(f"Error en commit final: {e}")
        try:
            cursor.rollback()
            logging.info("Rollback ejecutado")
        except:
            pass

    conn.close()
    print()  # Nueva línea al final

    # Solo mostrar resumen si hay errores
    if failed_queries > 0:
        if successful_queries > 0:
            print(f"        ⚠️  Parcial ({successful_queries}/{total_queries} exitosas)")
        else:
            print(f"        ❌ Todas fallaron (0/{total_queries})")
    
    if successful_queries == total_queries:
        return 0
    elif successful_queries > 0:
        return 1
    else:
        return 2

def select_query(tipo_query_select, query):
    # Si el tipo está especificado y no es 'auto', usar el tipo especificado
    if tipo_query_select is not None and tipo_query_select != 'auto':
        if tipo_query_select == 'true':
            return 'select'
        elif tipo_query_select == 'multiselect':
            return 'multiselect'
        elif tipo_query_select == 'mix':
            return 'mix'
        return tipo_query_select
    
    # Modo automático o sin especificar: analizar la consulta
    return auto_detect_query_type(query)

_STATEMENT_STARTERS_RE = re.compile(
    r'^\s*(INSERT|UPDATE|DELETE|MERGE|CREATE|DROP|ALTER|TRUNCATE|EXEC|EXECUTE|'
    r'DECLARE|SET|USE|GRANT|REVOKE|DENY|BACKUP|RESTORE|BEGIN|COMMIT|ROLLBACK|'
    r'IF|WHILE|WITH|SELECT|VALUES|GO)\b',
    re.IGNORECASE,
)


def _is_select_into(statement):
    """True solo si el INTO pertenece al SELECT inicial.

    El chequeo anterior (SELECT ... INTO con . cruzando todo) veia el INTO
    de un INSERT posterior cuando el SELECT no cerraba con punto y coma.
    Se recorta al primer ';' o a la primera linea que inicie otra sentencia.
    """
    if not re.match(r'^\s*SELECT\b', statement, re.IGNORECASE):
        return False
    head = statement
    semi = head.find(';')
    if semi != -1:
        head = head[:semi]
    lines = head.splitlines()
    if len(lines) > 1:
        keep = [lines[0]]
        for line in lines[1:]:
            if _STATEMENT_STARTERS_RE.match(line):
                break
            keep.append(line)
        head = '\n'.join(keep)
    return bool(
        re.search(r'^\s*SELECT\b[\s\S]*?\bINTO\b\s+(?!@)', head, re.IGNORECASE))


def auto_detect_query_type(query):
    """
    Detecta automáticamente el tipo de consulta basándose en su contenido.
    
    Returns:
        str: 'select', 'definition', 'multiselect', 'mix', o 'non_select'
    """
    # Limpiar la consulta de comentarios multilinea y espacios en blanco
    clean_query = re.sub(r'/\*.*?\*/', '', query, flags=re.DOTALL)  # Remover comentarios /* */
    clean_query = re.sub(r'--.*$', '', clean_query, flags=re.MULTILINE)  # Remover comentarios --
    clean_query = clean_query.strip()
    
    # Dividir en statements individuales - NUEVA LÓGICA
    # Primero intentar división por GO (como SSMS)
    if re.search(r'\bGO\b', clean_query, re.IGNORECASE):
        statements = [s.strip() for s in re.split(r'\bGO\b', clean_query, flags=re.IGNORECASE) if s.strip()]
    else:
        # Si no hay GO, intentar por punto y coma
        statements = [s.strip() for s in re.split(r';\s*', clean_query) if s.strip()]
    
    # Si solo hay un statement pero contiene múltiples keywords SQL, dividir por líneas vacías
    if len(statements) == 1:
        # Dividir por líneas vacías (dobles saltos de línea)
        potential_statements = [s.strip() for s in re.split(r'\n\s*\n', clean_query) if s.strip()]
        if len(potential_statements) > 1:
            statements = potential_statements
        else:
            # Como último recurso, dividir por saltos de línea y agrupar statements lógicos
            lines = [line.strip() for line in clean_query.split('\n') if line.strip()]
            statements = []
            current_statement = []
            
            for line in lines:
                # Detectar inicio de nuevo statement por keywords principales
                # Incluye los comandos del sistema que retornan resultados
                if re.match(r'^\s*(SELECT|WITH|INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|EXEC|EXECUTE|DECLARE|IF|WHILE|BEGIN|TRUNCATE|MERGE|BULK|GRANT|REVOKE|DENY|BACKUP|RESTORE|USE|SET|SP_\w+|XP_\w+|DBCC)\b', line, re.IGNORECASE):
                    if current_statement:
                        statements.append('\n'.join(current_statement))
                        current_statement = []
                    current_statement.append(line)
                else:
                    if current_statement:  # Solo agregar si ya hay un statement iniciado
                        current_statement.append(line)
            
            # Agregar el último statement si existe
            if current_statement:
                statements.append('\n'.join(current_statement))
    
    # DEBUG: Mostrar información de debug
    if DEBUG_MODE:
        print(f"DEBUG: Statements encontrados: {len(statements)}")
    
    # Contar tipos de statements
    select_count = 0
    non_select_count = 0
    definition_count = 0
    
    # Palabras clave que indican consultas que NO son SELECT (no exportan datos)
    non_select_keywords = [
        'INSERT', 'UPDATE', 'DELETE', 'CREATE', 'DROP', 'ALTER', 
        'TRUNCATE', 'EXEC', 'EXECUTE', 'MERGE', 'BULK',
        'GRANT', 'REVOKE', 'DENY', 'BACKUP', 'RESTORE',
        'USE ', 'SET ', 'DECLARE', 'IF ', 'WHILE ', 'BEGIN', 'COMMIT', 'ROLLBACK'
    ]
    
    # Comandos T-SQL reservados que SÍ retornan resultados (result sets)
    # Estos comandos del sistema siempre devuelven información/datos
    keywords_with_results = [
        'SP_HELP', 'SP_HELPTEXT', 'SP_TABLES', 'SP_COLUMNS', 'SP_PROCEDURES',
        'SP_DATABASES', 'SP_SERVER_INFO', 'SP_WHO', 'SP_WHO2', 'SP_EXECUTESQL',
        'XP_CMDSHELL', 'DBCC', 'SP_CATALOGS', 'SP_STATISTICS', 'SP_SPROC_COLUMNS',
        'SP_FKEYS', 'SP_PKEYS', 'SP_STORED_PROCEDURES', 'SP_SPECIAL_COLUMNS',
        'SP_TABLE_PRIVILEGES', 'SP_COLUMN_PRIVILEGES', 'SP_COLUMN_PRIVILEGES_EX',
        'SP_COLUMN_PRIVILEGES_EX', 'SP_INDEXES', 'SP_OBJECTFILEGROUP', 'SP_OACREATE',
        'SP_OAGETERRORINFO', 'SP_OLEDBINFO', 'EXEC_REMOTE', 'EXEC_REMOTE_REQ',
        'XP_REGENUMKEYS', 'XP_REGREAD', 'XP_REGREMOVEKEY', 'XP_REGREMOVEVALUE',
        'XP_REGWRITE', 'XP_ENUMGROUPS', 'XP_FILEEXIST', 'XP_GETNETNAME',
        'XP_GETFILEDETAILS', 'XP_FINDFILELOCK', 'XP_NTSEC_ENUMGROUPS',
        'SP_LINKEDSERVERS', 'SP_HELPDB', 'SP_HELPLOGIN', 'SP_HELPUSER',
        'SP_HELPFILE', 'SP_HELPFILEGROUP', 'SP_HELPROLE', 'SP_HELPREMOTELOGIN',
        'SP_HELPSORT', 'SP_HELPSTATS', 'SP_HELPTEXT', 'SP_HELPTYPE',
        'SP_HELPCONSTRAINT', 'SP_HELPINDEX', 'SP_HELPSERVER', 'SP_HELPTRIGGER',
        'SP_HELPMERGEPUBLICATION', 'SP_HELPMERGESUBSCRIPTION', 'SP_HELPMERGEPUBLICATION_SUBSCRIPTION',
        'SP_HELPQUEUED_TRANSACT', 'SP_HELPREPLFAILOVERMODE', 'SP_HELPSERVER'
    ]
    
    # Detectar patrones de definición (stored procedures, functions, etc.)
    definition_patterns = [
        r'\bOBJECT_ID\s*\(.*\)\s*IS\s+NOT\s+NULL.*SELECT\b',  # OBJECT_ID solo si es para SELECT (obtener definición)
        r'\bsys\.sql_modules\b',
        r'\bINFORMATION_SCHEMA\.ROUTINES\b',
        r'\bsys\.procedures\b',
        r'\bsys\.objects\b.*\btype\s*=.*[\'"]P[\'"]',
        r'\bdefinition\b.*\bFROM\b.*\bsys\.',
    ]
    # NOTA: Todos los SP_* (sp_help, sp_tables, sp_columns, etc.) y XP_* se manejan
    # como SELECT en keywords_with_results, NO como DEFINITION
    
    # Analizar cada statement
    for i, statement in enumerate(statements):
        if not statement:
            continue

        # SELECT ... INTO crea tabla (o #temp) y normalmente no retorna resultset exportable.
        # Debe tratarse como non_select para evitar validaciones de cursor.description.
        if _is_select_into(statement):
            non_select_count += 1
            if DEBUG_MODE:
                print(f"DEBUG: Statement {i+1} - SELECT INTO detectado (NON_SELECT)")
            continue
            
        # DEBUG: Mostrar cada statement
        if DEBUG_MODE:
            print(f"DEBUG: Statement {i+1}: {statement[:50]}...")
            
        # Verificar si es consulta de definición
        is_definition = False
        for pattern in definition_patterns:
            if re.search(pattern, statement, re.IGNORECASE):
                definition_count += 1
                is_definition = True
                if DEBUG_MODE:
                    print(f"DEBUG: Statement {i+1} - DEFINITION detectado")
                break
        
        if is_definition:
            continue
            
        # Obtener las primeras palabras del statement
        first_words = ' '.join(statement.split()[:3]).upper()
        
        # *** NUEVA VERIFICACIÓN: Comandos del sistema que retornan resultados ***
        # Estos comandos siempre devuelven result sets - TRATARLOS COMO SELECT
        is_keyword_with_results = False
        for keyword in keywords_with_results:
            if re.search(r'\b' + keyword + r'\b', statement, re.IGNORECASE):
                select_count += 1  # Clasificar como SELECT, no como definition
                is_keyword_with_results = True
                if DEBUG_MODE:
                    print(f"DEBUG: Statement {i+1} - COMANDO CON RESULTADOS detectado ({keyword})")
                break
        
        if is_keyword_with_results:
            continue
        
        # Manejo especial para bloques BEGIN...END: analizar el contenido interno
        # (no clasificar como non_select solo por la palabra BEGIN, hay que ver qué hay dentro)
        if re.match(r'^\s*BEGIN\b', statement, re.IGNORECASE):
            inner = re.sub(r'^\s*BEGIN\s*', '', statement, count=1, flags=re.IGNORECASE)
            inner = re.sub(r'\s*END\s*$', '', inner, flags=re.IGNORECASE).strip()
            if inner:
                has_inner_select = (
                    bool(re.search(r'\bSELECT\b(?!\s+@@)(?!\s+@\w+\s*=)', inner, re.IGNORECASE)) and
                    not bool(re.search(r'SELECT\s+@\w+\s*=', inner, re.IGNORECASE))
                )
                has_inner_dml = bool(re.search(
                    r'\b(INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|TRUNCATE|EXEC|EXECUTE|MERGE)\b',
                    inner, re.IGNORECASE
                ))
                if has_inner_select:
                    select_count += 1
                    if DEBUG_MODE:
                        print(f"DEBUG: Statement {i+1} - BEGIN block con SELECT detectado")
                if has_inner_dml:
                    non_select_count += 1
                    if DEBUG_MODE:
                        print(f"DEBUG: Statement {i+1} - BEGIN block con DML detectado")
                if not has_inner_select and not has_inner_dml:
                    non_select_count += 1
                    if DEBUG_MODE:
                        print(f"DEBUG: Statement {i+1} - BEGIN block vacío/sin DML/SELECT")
            else:
                non_select_count += 1
            continue  # Skip clasificación normal para bloques BEGIN
        
        # Verificar si es non-select
        is_non_select = False
        for keyword in non_select_keywords:
            if first_words.startswith(keyword):
                non_select_count += 1
                is_non_select = True
                if DEBUG_MODE:
                    print(f"DEBUG: Statement {i+1} - NON_SELECT detectado ({keyword.strip()})")
                break
        
        if is_non_select:
            continue
            
        # Verificar si es SELECT
        select_patterns = [
            r'\bSELECT\b(?!\s+@@)(?!\s+@\w+\s*=)',  # SELECT pero no SELECT @@variable ni SELECT @var =
            r'\bWITH\s+\w+.*\bAS\s*\(.*\bSELECT\b'  # CTE con SELECT
        ]
        
        for pattern in select_patterns:
            if re.search(pattern, statement, re.IGNORECASE):
                # Verificar que no sea solo SELECT para asignación de variables
                if not re.search(r'SELECT\s+@\w+\s*=', statement, re.IGNORECASE):
                    
                    # *** NUEVA VALIDACIÓN: Detectar si SELECT está dentro de predicado EXISTS ***
                    # Si el statement contiene (IF|WHERE|AND|OR) (NOT) EXISTS (...SELECT...), 
                    # entonces el SELECT es un predicado, no una consulta exportable
                    is_exists_predicate = bool(re.search(
                        r'\b(IF|WHERE|AND|OR)\s+(NOT\s+)?EXISTS\s*\(',
                        statement, 
                        re.IGNORECASE
                    ))
                    
                    if is_exists_predicate:
                        # Validación adicional: verificar que el SELECT esté efectivamente DENTRO del EXISTS
                        before_select = re.search(
                            r'\b(IF|WHERE|AND|OR)\s+(NOT\s+)?EXISTS\s*\(([^)]*)',
                            statement,
                            re.IGNORECASE
                        )
                        if before_select and re.search(r'\bSELECT\b', before_select.group(3), re.IGNORECASE):
                            non_select_count += 1
                            if DEBUG_MODE:
                                print(f"DEBUG: Statement {i+1} - SELECT dentro de EXISTS detectado (NON_SELECT predicado)")
                        else:
                            select_count += 1
                            if DEBUG_MODE:
                                print(f"DEBUG: Statement {i+1} - SELECT detectado")
                    else:
                        select_count += 1
                        if DEBUG_MODE:
                            print(f"DEBUG: Statement {i+1} - SELECT detectado")
                    break
    
    # DEBUG: Mostrar conteos finales
    if DEBUG_MODE:
        print(f"DEBUG: select_count={select_count}, non_select_count={non_select_count}, definition_count={definition_count}")
    
    # Lógica de decisión mejorada
    total_statements = select_count + non_select_count + definition_count
    
    # Si hay consultas de definición y es lo único, retornar definition
    if definition_count > 0 and select_count == 0 and non_select_count == 0:
        if DEBUG_MODE:
            print(f"DEBUG: Resultado final: definition")
        return 'definition'
    
    # *** NUEVO: Detectar tipos MIXTOS (SELECT + DELETE/UPDATE/INSERT) ***
    if select_count > 0 and non_select_count > 0:
        if DEBUG_MODE:
            print(f"DEBUG: Resultado final: mix (SELECT + non-SELECT detectado)")
        return 'mix'
    
    # Si hay múltiples SELECTs (y no hay non-select), usar multiselect
    if select_count > 1 and non_select_count == 0:
        if DEBUG_MODE:
            print(f"DEBUG: Resultado final: multiselect")
        return 'multiselect'
    
    # Si solo hay un SELECT, retornar select
    if select_count == 1 and non_select_count == 0:
        if DEBUG_MODE:
            print(f"DEBUG: Resultado final: select")
        return 'select'
    
    # Si solo hay non-select statements, retornar non_select
    if non_select_count > 0 and select_count == 0:
        if DEBUG_MODE:
            print(f"DEBUG: Resultado final: non_select")
        return 'non_select'
    
    # Por defecto, si no se puede determinar, asumir non_select
    if DEBUG_MODE:
        print(f"DEBUG: Resultado final: non_select (por defecto)")
    return 'non_select'

def main():
    args = parse_arguments()
    server = args.server
    database = args.database
    sql_file = args.sql_file
    split_semicolon = args.split_semicolon
    tipo_query_select = args.tipo_query_select
    result_dir = args.result_dir
    extension = args.extension
    out = sql_execute(server, database, sql_file, split_semicolon, tipo_query_select, result_dir, extension)
    exit(out)


# Función legacy para compatibilidad hacia atrás
def handle_select_query(cursor, sql_file, query, file_out_name, result_dir, extension=None):
    """Función legacy - redirige a handle_select_query_with_retry con parámetros None"""
    logging.warning("⚠️ Usando handle_select_query legacy - funcionalidad limitada sin retry")
    return handle_select_query_with_retry(cursor, sql_file, query, file_out_name, result_dir, extension, None, None, None)


if __name__ == "__main__":
    main()