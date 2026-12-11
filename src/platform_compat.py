"""Compatibilidad multiplataforma (Windows / macOS / Linux).

Solo usa la biblioteca estándar para que este módulo sea importable y
probable en cualquier equipo sin instalar dependencias del proyecto.
"""

import os
import platform as _platform
import shlex
import sys

POSIX_SHELLS = ("bash", "zsh", "sh")
POWERSHELL_SHELLS = ("powershell", "pwsh")
CMD_SHELLS = ("cmd", "command")


def is_windows():
    """True cuando el intérprete corre sobre Windows."""
    return os.name == "nt" or _platform.system().lower() == "windows"


def split_args(argumentos, windows=None):
    """Divide un string de argumentos en lista, con quoting según la plataforma."""
    if not argumentos:
        return []
    if isinstance(argumentos, (list, tuple)):
        return list(argumentos)
    win = is_windows() if windows is None else windows
    if not win:
        return shlex.split(argumentos, posix=True)
    # En Windows shlex posix=False conserva las comillas y respeta '\' de rutas;
    # se retira un nivel de comillas exteriores como hace CommandLineToArgvW.
    tokens = shlex.split(argumentos, posix=False)
    stripped = []
    for token in tokens:
        if len(token) >= 2 and token[0] == token[-1] and token[0] in ("'", '"'):
            stripped.append(token[1:-1])
        else:
            stripped.append(token)
    return stripped


def build_python_command(script_path, argumentos="", windows=None):
    """Comando portable para ejecutar un paso python (usa el intérprete actual)."""
    return [sys.executable, script_path] + split_args(argumentos, windows)


def build_shell_command(shell_type, script_abs_path, argumentos="", windows=None):
    """Comando portable (lista, sin shell=True) para ejecutar un paso shell."""
    win = is_windows() if windows is None else windows
    shell = (shell_type or "bash").strip().lower()
    args = split_args(argumentos, win)
    lower_script = script_abs_path.lower()

    if shell in POWERSHELL_SHELLS:
        exe = "powershell" if shell == "powershell" else "pwsh"
        return [exe, "-NoProfile", "-ExecutionPolicy", "Bypass",
                "-File", script_abs_path] + args

    if shell in CMD_SHELLS or lower_script.endswith((".bat", ".cmd")):
        return ["cmd", "/d", "/c", script_abs_path] + args

    if shell in POSIX_SHELLS or shell in ("git-bash", "gitbash"):
        if win and lower_script.endswith(".ps1"):
            # En Windows, un .ps1 con shell bash/sh resuelve a PowerShell.
            return ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                    "-File", script_abs_path] + args
        exe = shell if shell in POSIX_SHELLS else "bash"
        return [exe, script_abs_path] + args

    # Shell desconocido: conservar el fallback histórico (bash en POSIX;
    # en Windows, según extensión del script).
    if win:
        if lower_script.endswith(".ps1"):
            return ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                    "-File", script_abs_path] + args
        return ["cmd", "/d", "/c", script_abs_path] + args
    return ["bash", script_abs_path] + args


def format_command_for_log(argv, windows=None):
    """Representación legible del comando para los archivos .log."""
    win = is_windows() if windows is None else windows
    if win:
        import subprocess as _subprocess
        return _subprocess.list2cmdline(argv)
    return shlex.join(argv)


def other_pids(pids, current_pid):
    """Filtra el PID propio de una lista de PIDs (todo a string)."""
    current = str(current_pid).strip()
    return [p for p in (str(p).strip() for p in pids) if p and p != current]


def ensure_utf8_stdio():
    """Fuerza stdout/stderr a UTF-8 con errors='replace' (best-effort).

    En consolas Windows con codepage cp1252, los logs con emoji (✅⚠️🔑)
    tumban logging.emit con UnicodeEncodeError. Reconfigurar aquí protege
    cualquier invocación, con o sin launchers (que además exportan
    PYTHONUTF8=1 / PYTHONIOENCODING=utf-8). Devuelve True siempre.
    """
    for _stream_name in ("stdout", "stderr"):
        try:
            _stream = getattr(sys, _stream_name, None)
            _reconfigure = getattr(_stream, "reconfigure", None)
            if _reconfigure is None:
                continue
            _enc = (getattr(_stream, "encoding", "") or "").lower().replace("-", "")
            if _enc != "utf8":
                _reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    return True
