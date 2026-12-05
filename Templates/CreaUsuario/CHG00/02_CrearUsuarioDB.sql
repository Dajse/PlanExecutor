-- Run in Database to create user and grant permissions
CREATE USER {{USERNAME}} FROM LOGIN {{USERNAME}} WITH DEFAULT_SCHEMA=[Configuracion];
--acceso al  Lectura a esquema "Configuracion"
GRANT SELECT ON SCHEMA::[Configuracion] TO {{USERNAME}};