Network loss and latency

Symptoms: rising round trip time, packet loss, retransmits, timeouts between hosts although every service is up, link flaps in systemd or kernel logs.
Checks: network latency and loss metrics, interface errors, a provider incident.
Severity: P2 when users see timeouts.
First actions: find the lossy link, fail over to another path, open a ticket with the provider.
