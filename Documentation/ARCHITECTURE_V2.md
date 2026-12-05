# 🏗️ Arquitectura del Sistema - Plan Executor 2.0

## 🗓️ Generado: 31 de marzo de 2026

---

## 📐 Visión General del Sistema

**Plan Executor 2.0** es una herramienta de automatización que ejecuta planes de acción definidos en archivos YAML (`Plan.yml`) sobre bases de datos Azure SQL Server. Soporta tres tipos de pasos: SQL, Python y Shell.

### 🔧 Características Clave
- ✅ Automatización de ejecución de pasos (SQL, Python, Shell)
- ✅ Detección de procesos concurrentes para evitar interferencias
- ✅ Sistema de variables dinámicas `{{VARIABLE}}` en archivos SQL
- ✅ Reportes detallados en Markdown y CSV con timestamp único
- ✅ Modo debug global para troubleshooting
- ✅ Compatibilidad hacia atrás con planes existentes

---

## 🧩 Componentes Principales

| Módulo | Archivo | Responsabilidad |
|--------|--------|-----------------|
| **Orquestador** | `src/main.py` | Lee el Plan.yml, coordina pasos, genera reportes |
| **Ejecutor SQL** | `src/GenertateCSVv1_PRD.py` | Conexión a Azure SQL, ejecuta queries, exporta CSV |
| **Wrapper SQL** | `src/BD_SQL_Executor.py` | Re-exporta `sql_execute()` para compatibilidad |
| **Plan Config** | `workspace/<TK>/Plan.yml` | Define los pasos, servidores, scripts a ejecutar |
| **Resultados** | `workspace/<TK>/Result/` | Reportes CSV, Markdown, logs por paso |

---

## 🔄 Diagrama de Flujo Principal

```mermaid
flowchart TD
    A([▶ Inicio]) --> B["Leer argumentos CLI\n--workspace, --auto, --debug"]
    B --> C[Detectar procesos\nconcurrentes]
    C --> D{¿Proceso\nconcurrente?}
    D -- "⚠️ Sí" --> E[Mostrar advertencia]
    D -- No --> F
    E --> F["Leer Plan.yml\n(workspace/Plan.yml)"]
    F --> G["Inicializar\nResult/ + timestamp"]
    G --> H["Iterar Pasos\ndel Plan.yml"]
    
    H --> I{Tipo\ndel paso}
    
    I -- sql --> J["Extrae: Servidor,\nBaseDatos, Ruta,\nArchivos, Variables"]
    I -- python --> K["Extrae: Script,\nArgumentos"]
    I -- shell --> L["Extrae: Script,\nShell, Argumentos"]
    
    J --> J1["Detectar ambiente\nPROD/CERT/DEV"]
    J1 --> J2{Ejecutar\n= sí?}
    J2 -- No --> SKIP1[⏭️ Paso omitido]
    J2 -- Sí --> J3["Confirmar\nejecución\n(modo interactivo)"]
    J3 --> J4["Reemplazar\nvariables {{VAR}}\nen archivos SQL"]
    J4 --> J5["sql_execute()\nGenertateCSVv1_PRD.py"]
    J5 --> J6{Resultado}
    J6 -- "0 ✅" --> J7[Correcta]
    J6 -- "1 ⚠️" --> J8[Parcial]
    J6 -- "otro ❌" --> J9[Incorrecta]
    
    K --> K1{Ejecutar\n= sí?}
    K1 -- No --> SKIP2[⏭️ Paso omitido]
    K1 -- Sí --> K2["subprocess.run\npython3 script.py args"]
    K2 --> K3{returncode\n== 0?}
    K3 -- ✅ --> K4[Correcta]
    K3 -- ❌ --> K5[Incorrecta]
    
    L --> L1{Ejecutar\n= sí?}
    L1 -- No --> SKIP3[⏭️ Paso omitido]
    L1 -- Sí --> L2["Copiar script\na Result/Paso/"]
    L2 --> L3["subprocess.run\nbash/zsh script.sh"]
    L3 --> L4["Generar\nscript.log"]
    L4 --> L5{returncode\n== 0?}
    L5 -- ✅ --> L6[Correcta]
    L5 -- ❌ --> L7[Incorrecta]
    
    J7 & J8 & J9 & K4 & K5 & L6 & L7 & SKIP1 & SKIP2 & SKIP3 --> R["Escribir\nCSV logs\n(consolidado + por paso)"]
    R --> H
    
    H -- "Fin pasos" --> REP["Generar Reportes\nreporte_ejecucion_TIMESTAMP.csv\nreporte_ejecucion_TIMESTAMP.md"]
    REP --> FIN([🏁 Fin])
``` 

---

## 🗃️ Diagrama de Módulos y Dependencias

```mermaid
graph LR
    CLI["CLI / menu_proyectos.sh"] --> MAIN["main.py\n(Orquestador)"]
    MAIN --> YAML["Plan.yml\n(Configuración)"]
    MAIN --> GENCSV["GenertateCSVv1_PRD.py\n(Ejecutor SQL)"]
    MAIN --> BDWRAP["BD_SQL_Executor.py\n(Wrapper)"]
    BDWRAP --> GENCSV
    GENCSV --> AZURE_SQL["Azure SQL Server\n(pyodbc + AzureCliCredential)"]
    GENCSV --> CSV_OUT["Result/PasoN/\n*.csv / *.sql"]
    MAIN --> MD_REPORT["Result/\nreporte_ejecucion.md\nreporte_ejecucion.csv"]
    MAIN --> SUBPROCESS["subprocess\n(Python / Shell scripts)"]
``` 

---

## 📂 Estructura de Resultados

```
workspace/<TK>/Result/
├── reporte_ejecucion_YYYYMMDD_HHMMSS.csv   ← Consolidado
├── reporte_ejecucion_YYYYMMDD_HHMMSS.md    ← Detallado
├── Paso1/
│   ├── reporte_ejecucion_YYYYMMDD_HHMMSS.csv
│   └── <archivo>-YYYYMM-01.csv              ← Resultados de SELECT
├── Paso2/
│   └── <script>.log                        ← Log de script Shell
└── PasoN/
``` 

---

## 🚀 Recomendaciones para Uso

1. **Usar variables dinámicas** en SQL para personalizar consultas según entorno.
2. **Ejecutar en modo debug** para ver el flujo de ejecución y variables.
3. **Verificar el timestamp** en los reportes para evitar sobrescribir archivos.
4. **Usar el modo automático** para ejecutar planes sin interrupciones.
5. **Revisar el log de shell** para detectar errores en scripts.

> ✅ Este documento ha sido actualizado el 31 de marzo de 2026 para incluir mejoras en claridad, estructura y funcionalidades clave del sistema.