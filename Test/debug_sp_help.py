#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Test de Detección CON DEBUG - Para diagnosticar SP_HELP
"""

import sys
import os
import re
import chardet

# Leer el archivo
sql_file = "workspace/EJEMPLO-00000/01_scripts.sql"

with open(sql_file, 'rb') as f:
    raw_data = f.read()

result = chardet.detect(raw_data)
query = raw_data.decode(result['encoding'] or 'utf-8', errors='replace')

print("=" * 80)
print("🔍 DEBUG DETECCIÓN SP_HELP")
print("=" * 80)
print()
print("Contenido del archivo:")
print(query)
print()
print("=" * 80)
print()

# Simular la lógica de detección
DEBUG_MODE = True

# Limpiar comentarios y espacios en blanco
clean_query = re.sub(r'--[^\n]*', '', query)  # Eliminar comentarios de línea
clean_query = re.sub(r'/\*[\s\S]*?\*/', '', clean_query)  # Eliminar comentarios de bloque

# Dividir por GO
statements = re.split(r'\bGO\b', clean_query, flags=re.IGNORECASE)
statements = [s.strip() for s in statements if s.strip()]

print(f"Statements encontrados: {len(statements)}")
print()

for i, statement in enumerate(statements, 1):
    print(f"Statement {i}: {statement[:60]}")
    
    if not statement:
        print("   → Empty (skipped)")
        continue
    
    # Verificar keywords_with_results
    keywords_with_results = [
        'SP_HELP', 'SP_HELPTEXT', 'SP_TABLES', 'SP_COLUMNS', 'SP_PROCEDURES',
        'SP_DATABASES', 'SP_SERVER_INFO', 'SP_WHO', 'SP_WHO2', 'SP_EXECUTESQL',
        'XP_CMDSHELL', 'DBCC', 'SP_CATALOGS', 'SP_STATISTICS', 'SP_SPROC_COLUMNS',
    ]
    
    print(f"   Checking keywords_with_results...")
    found = False
    for keyword in keywords_with_results:
        pattern = r'\b' + keyword + r'\b'
        if re.search(pattern, statement, re.IGNORECASE):
            print(f"   ✅ ENCONTRADO: {keyword}")
            found = True
            break
    
    if not found:
        print(f"   ❌ NO ENCONTRADO en keywords_with_results")
        
        # Verificar qué detectó
        first_words = ' '.join(statement.split()[:3]).upper()
        print(f"   First words: {first_words}")
        
        non_select_keywords = [
            'INSERT', 'UPDATE', 'DELETE', 'CREATE', 'DROP', 'ALTER', 
            'TRUNCATE', 'EXEC', 'EXECUTE', 'MERGE', 'BULK',
            'GRANT', 'REVOKE', 'DENY', 'BACKUP', 'RESTORE',
            'USE ', 'SET ', 'DECLARE', 'IF ', 'WHILE ', 'BEGIN', 'COMMIT', 'ROLLBACK'
        ]
        
        for keyword in non_select_keywords:
            if first_words.startswith(keyword):
                print(f"   → Classificado como: NON_SELECT (startswith '{keyword}')")
                break
    
    print()
