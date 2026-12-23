Memory pressure

Symptoms: kernel 'Out of memory: Killed process', services restarted by systemd, resident memory climbing in metrics, 502 or 504 from nginx while the process restarts.
Checks: process_resident_memory_bytes, container or unit memory limit, recent deploys that change caching or batch sizes.
Severity: P1 if the checkout path restarts repeatedly, otherwise P2.
First actions: restart the unit, raise the limit, find the leak or the change that raised use.
