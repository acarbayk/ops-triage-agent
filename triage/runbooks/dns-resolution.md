DNS resolution

Symptoms: 'could not be resolved', 'Temporary failure in name resolution', SERVFAIL from the resolver, errors that name a host rather than refuse a connection.
Checks: resolver service logs, upstream resolver reachability, recent resolver or zone changes.
Severity: P2 when one dependency is unreachable by name, P1 when the whole site is.
First actions: restore the resolver, add a fallback resolver, flush caches.
