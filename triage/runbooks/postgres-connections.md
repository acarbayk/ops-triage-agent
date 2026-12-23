PostgreSQL connections

Symptoms: 'sorry, too many clients already' or 'remaining connection slots are reserved' in postgresql.log, connection count at max_connections, idle in transaction sessions.
Checks: pg connection metrics, leaks after a deploy, missing pooler.
Severity: P1 when checkout fails.
First actions: end idle-in-transaction sessions, add or fix the pooler, raise max_connections only as a stopgap.
