CPU saturation

Symptoms: CPU idle near zero, load average above core count, slow responses with no errors, request time rising in nginx access logs.
Checks: node_cpu usage, top processes in systemd logs, a busy-loop or runaway job, traffic spike.
Severity: P2 when pages are slow, P3 when only background work is slow.
First actions: find the hot process, throttle or restart it, scale out if traffic is the cause.
