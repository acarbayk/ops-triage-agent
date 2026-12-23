Cache (Redis)

Symptoms: 'Connection refused' to the cache port, redis-server stopped or restarting, cache hit rate dropping to zero, database load rising as a result.
Checks: redis unit state in systemd logs, memory limit, eviction counts.
Severity: P2 when the site slows, P1 when it fails.
First actions: restart the cache, check persistence and memory, protect the database while the cache refills.
