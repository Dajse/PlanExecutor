-- Test: Multiple SP_HELP commands
-- Should be executed separately, not as a batch

SP_HELP 'sysusers'
GO

SP_HELP 'sysobjects'
GO

SP_HELP 'syscolumns'
