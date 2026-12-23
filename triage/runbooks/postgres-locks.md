PostgreSQL locks

Symptoms: 'deadlock detected', 'canceling statement due to lock timeout', 'process ... still waiting for ShareLock', slow writes with low CPU.
Checks: blocked and blocking queries, long transactions, a migration or batch update holding locks.
Severity: P2 for slow writes, P1 if orders fail.
First actions: terminate the blocking session, retry the batch in smaller chunks, review the migration.
