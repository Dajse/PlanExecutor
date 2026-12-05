# 🏗️ Arquitectura del Sistema - Plan Executor 2.0

## 🗓️ Generado: 31 de marzo de 2026

---

## 📐 Visión General del Sistema

**Plan Executor 2.0** es una herramienta de automatización que ejecuta planes de acción definidos en archivos YAML (`Plan.yml`) sobre bases de datos Azure SQL Server. Soporta tres tipos de pasos: SQL, Python y Shell.

---

## 🧩 Componentes Principales

| Módulo | Archivo | Responsabilidad |
|--------|---------|-----------------|
| **Orquestador** | `src/main.py` | Lee el Plan.yml, coordina pasos, genera reportes |
| **Ejecutor SQL** | `src/GenertateCSVv1_PRD.py` | Conexión a Azure SQL, ejecuta queries, exporta CSV |
| **Wrapper SQL** | `src/BD_SQL_Executor.py` | Re-exporta `sql_execute` para compatibilidad |
| **Plan Config** | `workspace/<TK>/Plan.yml` | Define los pasos, servidores, scripts a ejecutar |
| **Resultados** | `workspace/<TK>/Result/` | Reportes CSV, Markdown, logs por paso |

### Lectura de `datetimeoffset` en Azure SQL

El ejecutor registra un conversor para `SQL_SS_TIMESTAMPOFFSET` (ODBC `-155`)
en todas las conexiones, incluidas las de recuperación de codificación. Evita
el error `HY106: ODBC SQL type -155 is not yet supported` al obtener resultados.
Los valores se exportan como texto `yyyy-mm-dd hh:mm:ss.fffffff +/-hh:mm`,
conservando los siete decimales y el offset original, sin convertir a UTC ni
modificar el script SQL. Los valores `NULL` mantienen el tratamiento existente.
Este conversor es independiente del modo Unicode `SQLExecDirectW`.

Referencia: [estructura ODBC y formato de datetimeoffset](https://learn.microsoft.com/sql/relational-databases/native-client-odbc-date-time/data-type-support-for-odbc-date-and-time-improvements).
Pruebas locales sin conexión a Azure:
`python -m unittest test_datetimeoffset -v`.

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

## 🔌 Diagrama de Conexión a Azure SQL

```mermaid
sequenceDiagram
    participant Main as main.py
    participant GCSV as GenertateCSVv1_PRD.py
    participant AzureID as AzureCliCredential
    participant SQL as Azure SQL Server

    Main->>GCSV: sql_execute(server, database, sql_file, ...)
    GCSV->>GCSV: detect_file_encoding(sql_file)
    GCSV->>GCSV: read_sql_file() → split por ; o GO
    GCSV->>AzureID: get_token("https://database.windows.net/")
    AzureID-->>GCSV: access_token
    GCSV->>GCSV: build_connection_string(server, database, token)
    GCSV->>SQL: pyodbc.connect(conn_string)
    GCSV->>GCSV: ensure_unicode_query(query) → N'...' transform
    loop Por cada query/batch
        GCSV->>SQL: cursor.execute(unicode_query)
        SQL-->>GCSV: rows / affected_rows
        alt SELECT / auto detect
            GCSV->>GCSV: exportar CSV con pandas
        else DML / DDL
            GCSV->>GCSV: registrar filas afectadas
        else DEFINITION (SP/Functions)
            GCSV->>GCSV: exportar definición .sql
        end
    end
    GCSV-->>Main: returncode (0=OK, 1=Parcial, 2=Error)
```

---

## 📁 Estructura de Workspace

```
workspace/
└── <TK>/                        ← Ticket/tarea (ej: VB-15127, CHG0140949)
    ├── Plan.yml                  ← Configuración del plan de ejecución
    ├── <carpeta_scripts>/        ← Scripts SQL/Shell/Python del plan
    │   ├── 01_Script.sql
    │   └── 02_Script.sql
    └── Result/                   ← Generado automáticamente
        ├── reporte_ejecucion_YYYYMMDD_HHMMSS.csv   ← Consolidado
        ├── reporte_ejecucion_YYYYMMDD_HHMMSS.md    ← Detallado
        ├── Paso1/
        │   ├── reporte_ejecucion_YYYYMMDD_HHMMSS.csv
        │   └── <archivo>-YYYYMMDD_HHMMSS.csv       ← Resultados de SELECT
        ├── Paso2/
        │   └── <script>.log                         ← Log de script Shell
        └── PasoN/
```

---

## ⚙️ Estructura del Plan.yml

```mermaid
classDiagram
    class PlanYML {
        +String TK
        +Dict Pasos
    }
    class Paso {
        +String Tipo : sql | python | shell
        +String Ejecutar : si | no
    }
    class PasoSQL {
        +String Servidor
        +String BaseDatos
        +String Ruta
        +String TipoQuery : simplequery | multiquery
        +String SubtipoQuery : select | noSelect | definition | auto
        +List~String~ Archivos : All | lista
        +String Extension
        +Dict Variables
    }
    class PasoPython {
        +String Script
        +String Argumentos
    }
    class PasoShell {
        +String Script
        +String Shell : bash | zsh
        +String Argumentos
    }

    PlanYML "1" --> "1..*" Paso
    Paso <|-- PasoSQL
    Paso <|-- PasoPython
    Paso <|-- PasoShell
```

---

## 🔧 Sistema de Variables

Los pasos SQL soportan variables en formato `{{NOMBRE_VARIABLE}}` definidas en el `Plan.yml`:

```mermaid
flowchart LR
    V["Plan.yml\nVariables:\n  ENV: PROD\n  TABLA: ventas"] --> R["reemplazar_variables_en_archivo()"]
    SQL["script.sql\nSELECT * FROM {{TABLA}}\nWHERE env='{{ENV}}'"] --> R
    R --> TEMP["temp_script.sql\nSELECT * FROM ventas\nWHERE env='PROD'"]
    TEMP --> EXEC["sql_execute()"]
    EXEC --> CLEANUP["Eliminar archivo temporal"]
```

---

## 🌍 Detección de Ambiente

| Patrón en servidor | Ambiente detectado |
|---|---|
| `*p01`, `*p02`, `...pNN` | `PRODUCCION` |
| `*c01`, `*c02`, `...cNN` | `CERTIFICACION` |
| `*d01`, `*d02`, `...dNN` | `DESARROLLO` |
| Otro | `NO_IDENTIFICADO` |

---

## 🔐 Autenticación

La autenticación a Azure SQL se realiza mediante **Azure CLI Credential** (`az login`):

```
AzureCliCredential → token OAuth2 → pyodbc connection string
```

No se usan passwords en texto plano. El token se obtiene en tiempo de ejecución del contexto activo de `az cli`.

---

## 📊 Tipos de Exportación (SubtipoQuery)

| SubtipoQuery | Comportamiento | Salida |
|---|---|---|
| `select` | Fuerza tratamiento como SELECT | `*.csv` |
| `noSelect` | Fuerza tratamiento como DML/DDL | Solo log de filas afectadas |
| `definition` | Fuerza tratamiento como definición de objetos | `*.sql` con definición |
| `auto` | Detección automática por análisis de contenido | `*.csv` / log / `*.sql` según corresponda |

---

## 🐛 Transformación Unicode

El módulo `GenertateCSVv1_PRD.py` aplica transformación Unicode en queries antes de ejecutarlos en Azure SQL. Ver [UNICODE_FIX_2026-03-11.md](UNICODE_FIX_2026-03-11.md) para detalles completos.

```
query → ensure_unicode_query() → N'texto con ñ/tildes' transformados
```

**Reglas:**
- Solo transforma strings que contienen caracteres no-ASCII
- Excluye comentarios SQL (`--` y `/* */`)
- Excluye aliases de columna (`'nombre' =`)
- Preserva strings ya prefijados con `N`
