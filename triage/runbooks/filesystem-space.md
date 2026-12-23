Disk space

Symptoms: 'No space left on device' in service or PostgreSQL logs, filesystem availability metric near zero, services exiting with errors on write.
Checks: node_filesystem_avail_ratio for the host; which service writes to that mountpoint; recent log or WAL growth.
Severity: P1 when the database or checkout path cannot write.
First actions: free space (rotate logs, remove old WAL archives or core dumps), then grow the volume.
