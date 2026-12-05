-- Run in Master to create login, then in target database to create user and grant permissions
CREATE LOGIN {{USERNAME}} WITH PASSWORD='{{PASSWORD}}';
CREATE USER {{USERNAME}} FROM LOGIN {{USERNAME}};