-- Run in Database to DELETE login
PRINT 'Verifying if login {{USERNAME}} exists...'
IF EXISTS (SELECT * FROM sys.server_principals WHERE name = '{{USERNAME}}')
BEGIN
    PRINT 'Login {{USERNAME}} exists. Deleting login...'
    DROP LOGIN [{{USERNAME}}]
END
ELSE
BEGIN
    PRINT 'Login {{USERNAME}} does not exist. No action needed.'
END 
