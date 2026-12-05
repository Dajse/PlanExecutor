-- Run in Database to DELETE user
PRINT 'Verifying if user {{USERNAME}} exists...'
IF EXISTS (SELECT * FROM sys.database_principals WHERE name = '{{USERNAME}}')
BEGIN
    PRINT 'User {{USERNAME}} exists. Deleting user...'
    DROP USER [{{USERNAME}}]
END
ELSE
BEGIN
    PRINT 'User {{USERNAME}} does not exist. No action needed.'
END 
