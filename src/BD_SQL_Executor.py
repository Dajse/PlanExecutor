# BD_SQL_Executor.py
# Este archivo actúa como un wrapper para mantener compatibilidad con el nombre BD_SQL_Executor

from GenertateCSVv1_PRD import sql_execute

# Re-exportar la función para mantener la interfaz esperada
__all__ = ['sql_execute']