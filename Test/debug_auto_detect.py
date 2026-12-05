#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Prueba directo de auto_detect_query_type CON DEBUG
"""

import sys
import os
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(__file__), '..', 'src')))

# Habilitar DEBUG antes de importar
os.environ['DEBUG'] = '1'

import chardet
from GenertateCSVv1_PRD import auto_detect_query_type

# Leer el archivo
sql_file = "workspace/EJEMPLO-00000/01_scripts.sql"

with open(sql_file, 'rb') as f:
    raw_data = f.read()

result = chardet.detect(raw_data)
query = raw_data.decode(result['encoding'] or 'utf-8', errors='replace')

print("=" * 80)
print("🧪 PRUEBA: auto_detect_query_type CON DEBUG")
print("=" * 80)
print()

# Inyectar DEBUG en el módulo
import GenertateCSVv1_PRD
GenertateCSVv1_PRD.DEBUG_MODE = True

# Detectar tipo
resultado = auto_detect_query_type(query)

print()
print("=" * 80)
print(f"RESULTADO FINAL: {resultado}")
print("=" * 80)
