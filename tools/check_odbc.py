#!/usr/bin/env python3
"""Pre-chequeo ODBC para Plan Executor 2.0.

Verifica (sin conectarse a ningun servidor):
  1. Arquitectura del interprete (32 vs 64 bits).
  2. Que pyodbc este instalado y que drivers ODBC ve.
  3. Que exista el driver esperado (SQL_ODBC_DRIVER o
     "ODBC Driver 18 for SQL Server", con fallback a 17).
  4. Pistas especificas del error 08001 "OpenSSL library could not
     be loaded": DLLs libssl/libcrypto duplicadas en el PATH
     (Windows) o falta de openssl a nivel sistema (macOS/Linux).

No instala nada a nivel sistema (requiere admin y varia por equipo):
solo informa y sale 0 si el driver esta visible, 1 si no.
"""
import os
import platform
import shutil
import struct
import sys


EXPECTED_DEFAULT = "ODBC Driver 18 for SQL Server"
FALLBACKS = ("ODBC Driver 17 for SQL Server",)


def warn(msg):
    print(f"⚠️  {msg}")


def ok(msg):
    print(f"✅ {msg}")


def info(msg):
    print(f"   {msg}")


def main():
    bits = struct.calcsize("P") * 8
    sistema = platform.system()
    print(f"Python: {sys.version.split()[0]} ({bits} bits) sobre {sistema}")
    print(f"Interprete: {sys.executable}")

    try:
        import pyodbc
    except ImportError:
        warn("pyodbc no esta instalado en este entorno.")
        info("Activa el entorno y corre: pip install -r requirements.txt")
        return 1

    try:
        drivers = pyodbc.drivers()
    except Exception as exc:  # noqa: BLE001 - el mensaje es el diagnostico
        warn(f"No se pudo listar drivers ODBC: {exc}")
        return 1

    # Preload OpenSSL (macOS): el mismo que create_connection_with_encoding
    # aplica antes de cada connect. Solo informa, no cambia el codigo de salida.
    try:
        sys.path.insert(0, os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "..", "src"))
        from ssl_preload import ensure_driver_ssl
        if ensure_driver_ssl():
            ok("Preload OpenSSL activo: el driver reutilizara libssl del sistema.")
        else:
            info("Preload OpenSSL no aplicado (solo actua en macOS con openssl@3).")
    except Exception as exc:  # noqa: BLE001 - best-effort
        warn(f"No se pudo verificar ssl_preload: {exc}")
    # Ruta de carga del driver (macOS): el driver 18 carga libssl por nombre;
    # sin DYLD_LIBRARY_PATH a brew openssl falla con 08001 (receta SQLPlanLab).
    # Solo informa; el menu la exporta al arrancar.
    if sistema.lower() == "darwin":
        brew_ssl = "/opt/homebrew/opt/openssl@3/lib"
        if brew_ssl in os.environ.get("DYLD_LIBRARY_PATH", "").split(":"):
            ok("DYLD_LIBRARY_PATH expone openssl@3 al driver.")
        else:
            warn("DYLD_LIBRARY_PATH no expone openssl@3 en este shell; "
                 "el menu la exporta al arrancar.")

    if drivers:
        print("Drivers ODBC visibles:")
        for d in drivers:
            print(f"   - {d}")
    else:
        warn("pyodbc no ve ningun driver ODBC instalado.")

    esperado = os.environ.get("SQL_ODBC_DRIVER", EXPECTED_DEFAULT)
    if os.path.isfile(esperado):
        ok(f"Driver por ruta directa: {esperado}")
        info("pyodbc no lo lista (no registrado); la conexion lo carga por path.")
        return 0
    if esperado in drivers:
        ok(f"Driver esperado encontrado: {esperado}")
        return 0

    for fb in FALLBACKS:
        if fb in drivers:
            warn(f"No esta '{esperado}' pero si '{fb}'.")
            info("Puedes usarlo con: SET SQL_ODBC_DRIVER="
                 f"\"{fb}\" (CMD) o $env:SQL_ODBC_DRIVER=\"{fb}\" (PowerShell).")
            return 0

    warn(f"Driver '{esperado}' NO visible para pyodbc ({bits} bits).")
    print()
    print("Como corregirlo (requiere admin, fuera de pip):")
    if sistema.lower() == "windows":
        info("1. Instala el driver x64 desde Microsoft: "
             "'ODBC Driver 18 for SQL Server - Windows x64'.")
        info("2. Instala el 'Visual C++ Redistributable x64' vigente y "
             "repara el driver si ya existia.")
        info("3. Revisa sombra de DLLs: ningun libssl-*.dll / libcrypto-*.dll "
             "ajeno (Anaconda, Git, Postgres) debe aparecer antes en el PATH.")
        for dll in ("libssl-3-x64.dll", "libssl-1_1-x64.dll",
                    "libcrypto-3-x64.dll", "libcrypto-1_1-x64.dll"):
            ruta = shutil.which(dll)
            if ruta:
                info(f"   PATH ve {dll} en: {ruta}")
        info("4. Verifica en odbcad32.exe (64 bits) que el driver aparece.")
    elif sistema.lower() == "darwin":
        info("1. brew install unixodbc msodbcsql18 (acepta la licencia).")
        info("2. brew install openssl@3 si el error 08001 persiste.")
    else:
        info("1. Instala el driver 18 segun tu distro (docs Microsoft).")
        info("2. Instala libssl3/openssl y unixodbc.")
    info("El error 08001 'OpenSSL library could not be loaded' "
         "no se arregla con pip: es dependencia del driver, no un paquete Python.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
