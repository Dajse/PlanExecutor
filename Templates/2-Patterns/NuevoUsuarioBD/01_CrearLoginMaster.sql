-- Run in Master to create login, then in target database to create user and grant permissions
PRINT 'Creando login {{USERNAME}}';
CREATE LOGIN {{USERNAME}} WITH PASSWORD='{{PASSWORD}}';

PRINT 'Creando usuario {{USERNAME}}';
CREATE USER {{USERNAME}} FROM LOGIN {{USERNAME}};