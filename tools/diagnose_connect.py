#!/usr/bin/env python3
"""Diagnostico lado a lado: PlanExecutor vs SQLPlanLab contra el mismo servidor.

No modifica nada: solo informa. Reproduce la ruta real de conexion del menu
(mismos imports, mismo token via `az`, misma cadena) y la compara con la de
SQLPlanLab en el MISMO proceso, mas una prueba TCP pura (DNS + puerto 1433)
para separar red de TLS/ODBC.

Uso desde la raiz del repo, con el venv activado:
    python tools/diagnose_connect.py [servidor] [base]
"""
import os
import socket
import struct
import subprocess
import sys
import traceback

SERVER = sys.argv[1] if len(sys.argv) > 1 else "sql-ejemplo.database.windows.net"
DATABASE = sys.argv[2] if len(sys.argv) > 2 else "bd-ejemplo"


def _ensure_driver_lib_path():
    """Re-lanza el script con DYLD_LIBRARY_PATH a brew openssl (macOS).

    La variable solo surte efecto si existe al arrancar el proceso;
    exportarla desde aqui ya seria tarde para dlopen. Idempotente:
    si ya esta o no hay brew openssl, sigue sin relanzar.
    """
    if sys.platform != "darwin":
        return
    for brew_ssl in ("/opt/homebrew/opt/openssl@3/lib",
                     "/usr/local/opt/openssl@3/lib"):
        if os.path.isdir(brew_ssl):
            break
    else:
        print("⚠️  No existe openssl@3 de Homebrew; el driver ODBC 18 puede fallar.")
        return
    if brew_ssl in os.environ.get("DYLD_LIBRARY_PATH", "").split(":"):
        return
    print(f"Relanzando con DYLD_LIBRARY_PATH={brew_ssl} ...", flush=True)
    os.execve(sys.executable, [sys.executable] + sys.argv,
              dict(os.environ, DYLD_LIBRARY_PATH=brew_ssl))

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO_ROOT, "src"))
# Comparativa opcional con SQLPlanLab si vive junto al repo (../SQLPlanLab);
# en otro caso esa seccion se omite sin fallar.
SQLPLANLAB_DIR = os.path.normpath(os.path.join(REPO_ROOT, "..", "SQLPlanLab", "python"))
if os.path.isdir(SQLPLANLAB_DIR):
    sys.path.insert(0, SQLPLANLAB_DIR)


def title(t):
    print(f"\n=== {t} ===")


def main():
    _ensure_driver_lib_path()  # debe ir antes de importar pyodbc/conectar
    title("0. Proceso")
    print(f"python: {sys.executable}")
    print(f"bits: {struct.calcsize('P') * 8}, plataforma: {sys.platform}")
    print(f"venv: {os.environ.get('VIRTUAL_ENV', '(no activado)')}")
    for var in ("OPENSSL_CONF", "SSL_CERT_FILE", "ODBCINI", "ODBCINSTINI",
                "DYLD_LIBRARY_PATH", "DYLD_FALLBACK_LIBRARY_PATH",
                "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy",
                "https_proxy", "all_proxy"):
        if os.environ.get(var):
            print(f"env {var}={os.environ[var]}")

    title("1. Modulos realmente importados")
    import GenertateCSVv1_PRD as g
    print(f"GenertateCSVv1_PRD: {g.__file__}")
    with open(g.__file__, encoding="utf-8") as f:
        src = f.read()
    print(f"contiene preload: {'ensure_driver_ssl()' in src}")
    from ssl_preload import ensure_driver_ssl
    print(f"ensure_driver_ssl() en este proceso: {ensure_driver_ssl()}")
    try:
        import sql_executor as s2
        print(f"SQLPlanLab sql_executor: {s2.__file__}")
    except ImportError:
        s2 = None
        print("SQLPlanLab no encontrado junto al repo; se omite la seccion 5b.")

    title("2. Cuenta Azure (misma que usa el menu)")
    try:
        out = subprocess.run(
            ["az", "account", "show", "--query",
             "{usuario:user.name, tenant:tenantId, sub:id}",
             "-o", "tsv"],
            capture_output=True, text=True, timeout=30)
        print("az account show:", out.stdout.strip() or out.stderr.strip())
    except Exception as exc:
        print(f"az account show fallo: {exc}")

    title("3. TCP puro (sin ODBC)")
    try:
        infos = socket.getaddrinfo(SERVER, 1433, type=socket.SOCK_STREAM)
        print(f"DNS resuelve a: {sorted({i[4][0] for i in infos})}")
        s = socket.create_connection((SERVER, 1433), timeout=10)
        s.close()
        print("TCP 1433: OK (el puerto abre; si ODBC falla es TLS/driver, no red)")
        tcp_ok = True
    except Exception:
        print("TCP 1433: FALLO")
        traceback.print_exc(limit=1)
        tcp_ok = False

    title("4. Token + cadena (redactada)")
    try:
        token = g.get_database_token()
        print(f"token obtenido: si ({len(token[0])} chars)")
    except Exception:
        print("get_database_token FALLO:")
        traceback.print_exc(limit=2)
        return 1
    conn_str, _ = g.build_connection_string(SERVER, DATABASE, token)
    print(f"cadena: {conn_str}")

    title("5a. PlanExecutor: create_connection_with_encoding")
    print("(intentando, puede tardar ~30s...)")
    try:
        conn, strat = g.create_connection_with_encoding(SERVER, DATABASE, token, "utf-8")
        print(f"CONECTO (estrategia {strat})")
        conn.close()
        p1_ok = True
    except Exception:
        print("FALLO:")
        traceback.print_exc(limit=2)
        p1_ok = False

    title("5b. SQLPlanLab: create_connection (mismo token, mismo proceso)")
    if s2 is None:
        print("(omitida: SQLPlanLab no disponible)")
        p2_ok = None
    else:
        print("(intentando, puede tardar ~30s...)")
        try:
            conn2 = s2.create_connection(SERVER, DATABASE, token, attempts=1,
                                         retry_delay=0.1, login_timeout=15)
            print("CONECTO")
            conn2.close()
            p2_ok = True
        except Exception:
            print("FALLO:")
            traceback.print_exc(limit=2)
            p2_ok = False

    title("Resumen")
    print(f"TCP={tcp_ok} PlanExecutor={p1_ok} SQLPlanLab={p2_ok}")
    return 0 if p1_ok else 1


if __name__ == "__main__":
    sys.exit(main())
