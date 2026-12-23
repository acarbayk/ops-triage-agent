Upstream dependencies

Symptoms: 'connect() failed (111: Connection refused) while connecting to upstream', 'upstream timed out', a third party API returning 5xx, circuit breaker open lines.
Checks: the dependency's health and status page, whether it is ours or external, error rate by endpoint.
Severity: P2 or P1 depending on whether checkout depends on it.
First actions: confirm the dependency is down, enable fallback or queue, contact the owner.
