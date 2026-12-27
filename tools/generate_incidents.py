"""Deterministic generator for the 25 sample incidents.

Every name, address and message is invented. Log line formats follow real
nginx (access and error), PostgreSQL (log_line_prefix '%m [%p] %u@%d ') and
systemd/journald short output, so the agent reads realistic text.

Run:  python tools/generate_incidents.py

It rewrites incidents/dev/ and incidents/test/ and leaves every other folder
under incidents/, such as incidents/work/, untouched.
"""

from __future__ import annotations

import hashlib
import json
import random
import shutil
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "incidents"

CAUSES = [
    "disk_full",
    "memory_exhaustion",
    "cpu_saturation",
    "database_connections_exhausted",
    "database_locks",
    "bad_deploy_or_config_change",
    "certificate_expiry",
    "dns_failure",
    "upstream_dependency_down",
    "network_loss_or_latency",
    "cache_down",
    "scheduled_job_overload",
]

LOG_FILES = {
    "nginx_access": "logs/nginx-access.log",
    "nginx_error": "logs/nginx-error.log",
    "postgres": "logs/postgresql.log",
    "systemd": "logs/systemd.log",
}

UTC = timezone.utc
STEP_MIN = 2  # metric sampling step
BEFORE_MIN = 40
AFTER_MIN = 20


# ---------------------------------------------------------------- formats
def f_access(dt, ip, method, path, status, size, rt, urt="-", ua="Mozilla/5.0"):
    return (
        f'{ip} - - [{dt:%d/%b/%Y:%H:%M:%S} +0000] "{method} {path} HTTP/1.1" '
        f'{status} {size} "-" "{ua}" rt={rt:.3f} urt={urt}'
    )


def f_nginx_err(dt, level, pid, cid, msg, client=None, request=None, upstream=None):
    tail = ""
    if client:
        tail += f", client: {client}, server: shop.example.test"
    if request:
        tail += f', request: "{request}"'
    if upstream:
        tail += f', upstream: "{upstream}", host: "shop.example.test"'
    return f"{dt:%Y/%m/%d %H:%M:%S} [{level}] {pid}#{pid}: *{cid} {msg}{tail}"


def f_pg(dt, pid, level, msg, who="shop@shopdb"):
    prefix = f"{who} " if who else ""
    return f"{dt:%Y-%m-%d %H:%M:%S}.{dt.microsecond // 1000:03d} UTC [{pid}] {prefix}{level}:  {msg}"


def f_sd(dt, host, unit, msg):
    return f"{dt:%b %e %H:%M:%S} {host} {unit}: {msg}"


# ---------------------------------------------------------------- model
@dataclass
class Fault:
    cause: str
    severity: str
    t0: datetime
    alerts: list = field(default_factory=list)
    logs: dict = field(default_factory=lambda: defaultdict(list))
    metrics: list = field(default_factory=list)  # (name, labels, fn(minutes)->value)
    changes: list = field(default_factory=list)
    evidence: list = field(default_factory=list)

    def at(self, minutes, seconds=0):
        return self.t0 + timedelta(minutes=minutes, seconds=seconds)

    def alert(self, name, host, service, sev, summary, offset, **extra):
        labels = {"alertname": name, "instance": host, "service": service, "severity": sev}
        labels.update(extra)
        self.alerts.append(
            {"labels": labels, "summary": summary, "startsAt": self.at(offset)}
        )

    def log(self, kind, dt, line, ev=False):
        self.logs[kind].append((dt, line))
        if ev:
            self.evidence.append({"file": LOG_FILES[kind], "line": line})

    def metric(self, name, labels, fn):
        self.metrics.append((name, labels, fn))


def ramp(base, peak, start, length):
    def fn(m):
        if m < start:
            return base
        if m >= start + length:
            return peak
        return base + (peak - base) * (m - start) / length

    return fn


def step(base, peak, start):
    return lambda m: peak if m >= start else base


# ---------------------------------------------------------------- fault builders
def disk_full(rng, t0, v):
    if v == 0:
        host, sev = "db-1", "P1"
        f = Fault("disk_full", sev, t0)
        f.alert("DiskSpaceCritical", host, "postgres", "critical",
                "Filesystem /var/lib/postgresql on db-1 has less than 2% space left", 0,
                mountpoint="/var/lib/postgresql")
        f.alert("PostgresWriteErrors", host, "postgres", "critical",
                "PostgreSQL on db-1 is failing writes", 3)
        f.alert("ApiHighErrorRate", "api-1", "shop-api", "warning",
                "shop-api 5xx rate above 5% for 3 minutes", 4)
        f.metric("node_filesystem_avail_ratio", {"instance": host, "mountpoint": "/var/lib/postgresql"},
                 ramp(0.21, 0.01, -30, 30))
        f.metric("http_requests_5xx_ratio", {"service": "shop-api"}, step(0.002, 0.34, 3))
        for i in range(3):
            f.log("postgres", f.at(-1, 20 * i + 5), f_pg(f.at(-1, 20 * i + 5), 3100 + i, "WARNING",
                  "checkpoints are occurring too frequently (14 seconds apart)", who=""))
        f.log("postgres", f.at(0, 12), f_pg(f.at(0, 12), 3188, "ERROR",
              'could not extend file "base/16384/16402": No space left on device'), ev=True)
        f.log("postgres", f.at(0, 15), f_pg(f.at(0, 15), 3188, "HINT",
              "Check free disk space."))
        f.log("postgres", f.at(1, 2), f_pg(f.at(1, 2), 1204, "PANIC",
              'could not write to file "pg_wal/xlogtemp.1204": No space left on device', who=""), ev=True)
        f.log("systemd", f.at(1, 5), f_sd(f.at(1, 5), host, "systemd[1]",
              "postgresql@16-main.service: Main process exited, code=dumped, status=6/ABRT"), ev=True)
        f.log("systemd", f.at(1, 7), f_sd(f.at(1, 7), host, "systemd[1]",
              "postgresql@16-main.service: Failed with result 'core-dump'."))
        _bad_gateway(rng, f, 3, 12, "502", "upstream prematurely closed connection")
    else:
        host, sev = "edge-1", "P2"
        f = Fault("disk_full", sev, t0)
        f.alert("DiskSpaceCritical", host, "nginx", "critical",
                "Filesystem /var on edge-1 has less than 3% space left", 0, mountpoint="/var")
        f.alert("NginxUploadErrors", host, "nginx", "warning",
                "nginx on edge-1 returns 5xx for upload requests", 5)
        f.metric("node_filesystem_avail_ratio", {"instance": host, "mountpoint": "/var"},
                 ramp(0.18, 0.015, -25, 25))
        f.metric("http_requests_5xx_ratio", {"service": "nginx"}, step(0.001, 0.12, 5))
        for i in range(6):
            dt = f.at(1 + i, rng.randint(0, 50))
            line = f_nginx_err(dt, "crit", 902, 7700 + i,
                               'pwrite() "/var/lib/nginx/body/00000041%02d" failed (28: No space left on device)' % i,
                               client=f"10.0.3.{20 + i}", request="POST /api/uploads HTTP/1.1")
            f.log("nginx_error", dt, line, ev=(i == 0))
            dt2 = dt + timedelta(milliseconds=40)
            f.log("nginx_access", dt2, f_access(dt2, f"10.0.3.{20 + i}", "POST", "/api/uploads", 500, 177, 0.021))
        f.log("systemd", f.at(0, 30), f_sd(f.at(0, 30), host, "systemd[1]",
              "logrotate.service: Failed with result 'exit-code'."))
        f.log("systemd", f.at(0, 31), f_sd(f.at(0, 31), host, "logrotate[3140]",
              "error: error creating output file /var/log/nginx/access.log.1: No space left on device"), ev=True)
    return f


def _bad_gateway(rng, f, start, count, status, reason, host="api-1"):
    for i in range(count):
        dt = f.at(start + i * 0.3, rng.randint(0, 20))
        ip = f"10.0.3.{rng.randint(10, 90)}"
        path = rng.choice(["/api/orders", "/api/cart", "/api/checkout", "/api/products"])
        f.log("nginx_access", dt, f_access(dt, ip, rng.choice(["GET", "POST"]), path, int(status), 157, 0.004 + rng.random() / 50, "0.004"))
        if i % 3 == 0:
            f.log("nginx_error", dt, f_nginx_err(dt, "error", 902, 8000 + i,
                  f"{reason} while reading response header from upstream",
                  client=ip, request=f"GET {path} HTTP/1.1", upstream="http://10.0.2.5:8000" + path))


def memory_exhaustion(rng, t0, v):
    host = "api-1" if v == 0 else "worker-1"
    svc = "shop-api" if v == 0 else "report-worker"
    proc = "gunicorn" if v == 0 else "python3"
    sev = "P2"
    f = Fault("memory_exhaustion", sev, t0)
    f.alert("HostMemoryCritical", host, svc, "critical",
            f"Available memory on {host} below 4% for 5 minutes", 0)
    f.alert("ServiceRestarting", host, svc, "warning",
            f"{svc} restarted 3 times in 10 minutes", 4)
    f.metric("node_memory_available_ratio", {"instance": host}, ramp(0.55, 0.02, -30, 30))
    f.metric("service_restarts_total", {"service": svc}, step(0, 3, 4))
    f.metric("node_swap_used_ratio", {"instance": host}, ramp(0.05, 0.98, -20, 20))
    for i in range(3):
        dt = f.at(2 + 2 * i, rng.randint(0, 30))
        pid = 4100 + i * 37
        f.log("systemd", dt, f_sd(dt, host, "kernel",
              f"Out of memory: Killed process {pid} ({proc}) total-vm:{6200000 + i * 1000}kB, "
              f"anon-rss:{5100000 + i * 900}kB, file-rss:0kB, shmem-rss:0kB, UID:998"), ev=(i == 0))
        dt2 = dt + timedelta(seconds=1)
        f.log("systemd", dt2, f_sd(dt2, host, "systemd[1]",
              f"{svc}.service: A process of this unit has been killed by the OOM killer."), ev=(i == 1))
        dt3 = dt + timedelta(seconds=3)
        f.log("systemd", dt3, f_sd(dt3, host, "systemd[1]",
              f"{svc}.service: Failed with result 'oom-kill'."))
        dt4 = dt + timedelta(seconds=8)
        f.log("systemd", dt4, f_sd(dt4, host, "systemd[1]", f"{svc}.service: Scheduled restart job, restart counter is at {i + 1}."))
    if v == 0:
        _bad_gateway(rng, f, 2, 14, "502", "recv() failed (104: Connection reset by peer)")
    return f


def cpu_saturation(rng, t0, v):
    host = "api-1"
    f = Fault("cpu_saturation", "P3" if v == 1 else "P2", t0)
    f.alert("HostCpuSaturated", host, "shop-api", "warning",
            "CPU usage on api-1 above 95% for 10 minutes", 0)
    f.alert("ApiLatencyHigh", host, "shop-api", "warning",
            "shop-api p95 latency above 4 seconds", 3)
    f.metric("node_cpu_busy_ratio", {"instance": host}, ramp(0.38, 0.98, -10, 8))
    f.metric("http_request_p95_seconds", {"service": "shop-api"}, ramp(0.21, 6.4, -5, 8))
    f.metric("http_requests_per_second", {"service": "nginx"}, ramp(85, 640, -10, 6))
    for i in range(30):
        dt = f.at(-8 + i * 0.6, rng.randint(0, 30))
        f.log("nginx_access", dt, f_access(dt, "203.0.113.77", "GET", f"/api/products?page={i + 1}", 200, 48211,
              2.1 + rng.random() * 4, "2.050", ua="ScrapeBot/2.3 (+http://bots.example.test)"), ev=(i in (0, 15)))
    for i in range(5):
        dt = f.at(2 + i, rng.randint(0, 40))
        ip = f"10.0.3.{40 + i}"
        f.log("nginx_error", dt, f_nginx_err(dt, "error", 902, 9100 + i,
              "upstream timed out (110: Connection timed out) while reading response header from upstream",
              client=ip, request="GET /api/checkout HTTP/1.1", upstream="http://10.0.2.5:8000/api/checkout"))
        f.log("nginx_access", dt, f_access(dt, ip, "GET", "/api/checkout", 504, 167, 60.001, "60.000"))
    return f


def database_connections_exhausted(rng, t0, v):
    f = Fault("database_connections_exhausted", "P1" if v == 0 else "P2", t0)
    f.alert("PostgresConnectionsHigh", "db-1", "postgres", "critical",
            "PostgreSQL connections at 100% of max_connections (100)", 0)
    f.alert("ApiHighErrorRate", "api-1", "shop-api", "critical",
            "shop-api 5xx rate above 25%", 2)
    f.metric("pg_connections_ratio", {"instance": "db-1"}, ramp(0.35, 1.0, -15, 15))
    f.metric("pg_idle_in_transaction", {"instance": "db-1"}, ramp(2, 71, -15, 15))
    f.metric("http_requests_5xx_ratio", {"service": "shop-api"}, step(0.003, 0.41, 2))
    for i in range(8):
        dt = f.at(0, i * 7 + rng.randint(0, 5))
        who = rng.choice(["shop@shopdb", "shop@shopdb", "reports@shopdb"])
        f.log("postgres", dt, f_pg(dt, 5000 + i, "FATAL",
              "sorry, too many clients already", who=who), ev=(i == 0))
        if i % 2 == 0:
            dt2 = dt + timedelta(seconds=1)
            f.log("postgres", dt2, f_pg(dt2, 5100 + i, "FATAL",
                  "remaining connection slots are reserved for non-replication superuser connections",
                  who="shop@shopdb"), ev=(i == 2))
    dt = f.at(-4)
    f.log("postgres", dt, f_pg(dt, 4902, "LOG",
          "could not receive data from client: Connection reset by peer", who=""))
    _bad_gateway(rng, f, 2, 16, "500", "upstream sent too big header", host="api-1")
    return f


def database_locks(rng, t0, v):
    f = Fault("database_locks", "P2", t0)
    f.alert("PostgresLocksWaiting", "db-1", "postgres", "warning",
            "More than 20 PostgreSQL sessions waiting on locks", 0)
    f.alert("CheckoutSlow", "api-1", "shop-api", "warning",
            "Checkout p95 latency above 10 seconds", 2)
    f.metric("pg_locks_waiting", {"instance": "db-1"}, ramp(0, 38, -6, 6))
    f.metric("http_request_p95_seconds", {"service": "shop-api"}, ramp(0.3, 14.0, -5, 7))
    f.metric("node_cpu_busy_ratio", {"instance": "db-1"}, ramp(0.30, 0.34, -10, 10))
    holder = 6021
    dt = f.at(-6)
    f.log("postgres", dt, f_pg(dt, holder, "LOG",
          "statement: UPDATE inventory SET stock = stock - 1 WHERE sku = 'SKU-2291'"))
    for i in range(6):
        dt = f.at(-1, 5 * i)
        pid = 6100 + i
        f.log("postgres", dt, f_pg(dt, pid, "LOG",
              f"process {pid} still waiting for ShareLock on transaction 99231 after 1000.{102 + i} ms"), ev=(i == 0))
        f.log("postgres", dt + timedelta(milliseconds=2), f_pg(dt, pid, "DETAIL",
              f"Process holding the lock: {holder}. Wait queue: {pid}."))
    dt = f.at(1, 12)
    f.log("postgres", dt, f_pg(dt, 6107, "ERROR", "deadlock detected"), ev=True)
    f.log("postgres", dt + timedelta(milliseconds=1), f_pg(dt, 6107, "DETAIL",
          "Process 6107 waits for ShareLock on transaction 99240; blocked by process 6108."))
    dt = f.at(2, 40)
    f.log("postgres", dt, f_pg(dt, holder, "LOG",
          "duration: 412551.220 ms  statement: SELECT * FROM inventory WHERE sku = 'SKU-2291' FOR UPDATE"), ev=True)
    for i in range(10):
        dt = f.at(1 + i * 0.4, rng.randint(0, 20))
        f.log("nginx_access", dt, f_access(dt, f"10.0.3.{50 + i}", "POST", "/api/checkout", 200, 902,
              9 + rng.random() * 6, "9.800"))
    return f


def bad_deploy_or_config_change(rng, t0, v):
    f = Fault("bad_deploy_or_config_change", "P1" if v == 0 else "P2", t0)
    if v == 0:
        f.alert("ApiHighErrorRate", "api-1", "shop-api", "critical", "shop-api 5xx rate above 50%", 0)
        f.alert("ServiceFlapping", "api-1", "shop-api", "critical", "shop-api restarted 6 times in 5 minutes", 1)
        f.changes.append({"time": f.at(-3), "type": "deploy", "service": "shop-api",
                          "description": "Deploy shop-api v2.14.0 (was v2.13.2): new pricing module, ORDERS_SCHEMA=v3",
                          "author": "pipeline"})
        f.metric("http_requests_5xx_ratio", {"service": "shop-api"}, step(0.002, 0.62, 0))
        f.metric("service_restarts_total", {"service": "shop-api"}, ramp(0, 6, 0, 5))
        for i in range(5):
            dt = f.at(0, 45 * i + 5)
            f.log("systemd", dt, f_sd(dt, "api-1", "shop-api[7" + str(100 + i) + "]",
                  "ModuleNotFoundError: No module named 'pricing_v3'"), ev=(i == 0))
            f.log("systemd", dt + timedelta(seconds=1), f_sd(dt, "api-1", "systemd[1]",
                  "shop-api.service: Main process exited, code=exited, status=1/FAILURE"), ev=(i == 1))
            f.log("systemd", dt + timedelta(seconds=6), f_sd(dt, "api-1", "systemd[1]",
                  f"shop-api.service: Scheduled restart job, restart counter is at {i + 1}."))
        f.log("systemd", f.at(-3, 20), f_sd(f.at(-3, 20), "api-1", "systemd[1]", "Started shop-api.service - Shop API (v2.14.0)."))
        _bad_gateway(rng, f, 0, 18, "502", "connect() failed (111: Connection refused)")
    else:
        f.alert("EdgeHighErrorRate", "edge-1", "nginx", "critical", "nginx 5xx rate above 30%", 0)
        f.alert("NginxReloadFailed", "edge-1", "nginx", "warning", "nginx configuration reload failed", 0)
        f.changes.append({"time": f.at(-2), "type": "config", "service": "nginx",
                          "description": "Update /etc/nginx/conf.d/shop.conf: add rate-limit and proxy header block",
                          "author": "m.demir"})
        f.metric("http_requests_5xx_ratio", {"service": "nginx"}, step(0.001, 0.31, 0))
        f.log("systemd", f.at(-1, 55), f_sd(f.at(-1, 55), "edge-1", "nginx[3301]",
              'nginx: [emerg] unknown directive "proxy_pas" in /etc/nginx/conf.d/shop.conf:14'), ev=True)
        f.log("systemd", f.at(-1, 56), f_sd(f.at(-1, 56), "edge-1", "systemd[1]",
              "nginx.service: Control process exited, code=exited, status=1/FAILURE"))
        f.log("systemd", f.at(-1, 57), f_sd(f.at(-1, 57), "edge-1", "systemd[1]",
              "Failed to reload nginx.service - A high performance web server."), ev=True)
        for i in range(12):
            dt = f.at(0, 15 * i + rng.randint(0, 9))
            ip = f"10.0.3.{60 + i}"
            f.log("nginx_access", dt, f_access(dt, ip, "GET", "/api/products", 404, 146, 0.001, "-"), ev=(i == 0))
    return f


def certificate_expiry(rng, t0, v):
    f = Fault("certificate_expiry", "P1" if v == 0 else "P2", t0)
    if v == 0:
        f.alert("CertificateExpired", "edge-1", "nginx", "critical",
                "TLS certificate for shop.example.test expired", 0, domain="shop.example.test")
        f.alert("ProbeFailing", "probe-1", "blackbox", "critical",
                "HTTPS probe for https://shop.example.test failing", 1)
        f.metric("probe_ssl_cert_days_left", {"domain": "shop.example.test"}, lambda m: -m / 1440)
        f.metric("probe_success", {"target": "https://shop.example.test"}, step(1, 0, 0))
        f.log("systemd", f.at(-30), f_sd(f.at(-30), "edge-1", "certbot[1822]",
              "Failed to renew certificate shop.example.test with error: Some challenges have failed."), ev=True)
        f.log("systemd", f.at(-29, 50), f_sd(f.at(-29, 50), "edge-1", "systemd[1]",
              "certbot.service: Failed with result 'exit-code'."))
        for i in range(10):
            dt = f.at(0, 20 * i)
            f.log("nginx_error", dt, f_nginx_err(dt, "info", 902, 9500 + i,
                  "SSL_do_handshake() failed (SSL: error:0A000415:SSL routines::sslv3 alert certificate expired:SSL alert number 46) while SSL handshaking",
                  client=f"198.51.100.{20 + i}"), ev=(i == 0))
        f.log("systemd", f.at(0, 2), f_sd(f.at(0, 2), "edge-1", "nginx[912]",
              'nginx: [warn] the certificate "/etc/letsencrypt/live/shop.example.test/fullchain.pem" has expired (notAfter=Dec 24 00:00:00 2026 GMT)'), ev=True)
    else:
        f.alert("UpstreamTlsFailing", "edge-1", "nginx", "critical",
                "nginx failing TLS handshakes to internal API upstream", 0)
        f.alert("ApiHighErrorRate", "edge-1", "nginx", "warning", "nginx 5xx rate above 20%", 1)
        f.metric("probe_ssl_cert_days_left", {"domain": "api.internal.example.test"}, lambda m: -m / 1440)
        f.metric("http_requests_5xx_ratio", {"service": "nginx"}, step(0.002, 0.22, 1))
        for i in range(8):
            dt = f.at(0, 25 * i + 3)
            f.log("nginx_error", dt, f_nginx_err(dt, "error", 902, 9600 + i,
                  "upstream SSL certificate verify error: (10:certificate has expired) while SSL handshaking to upstream",
                  client=f"10.0.3.{30 + i}", request="GET /api/orders HTTP/1.1",
                  upstream="https://api.internal.example.test:8443/api/orders"), ev=(i < 2))
            f.log("nginx_access", dt, f_access(dt, f"10.0.3.{30 + i}", "GET", "/api/orders", 502, 157, 0.012, "0.011"))
    return f


def dns_failure(rng, t0, v):
    f = Fault("dns_failure", "P2", t0)
    f.alert("DnsLookupFailures", "edge-1", "nginx", "critical",
            "DNS resolution failing for internal.example.test names", 0)
    f.alert("ApiHighErrorRate", "edge-1", "nginx", "warning", "nginx 5xx rate above 15%", 2)
    f.metric("probe_dns_success", {"resolver": "10.0.0.2"}, step(1, 0, 0))
    f.metric("http_requests_5xx_ratio", {"service": "nginx"}, step(0.002, 0.19, 2))
    f.metric("node_cpu_busy_ratio", {"instance": "api-1"}, ramp(0.31, 0.33, -10, 10))
    f.log("systemd", f.at(-1, 30), f_sd(f.at(-1, 30), "edge-1", "systemd-resolved[612]",
          "Using degraded feature set UDP instead of UDP+EDNS0 for DNS server 10.0.0.2."))
    for i in range(3):
        dt = f.at(0, 30 * i)
        f.log("systemd", dt, f_sd(dt, "edge-1", "systemd-resolved[612]",
              "Server returned error: SERVFAIL, retrying transaction with reduced feature level UDP."), ev=(i == 0))
    for i in range(7):
        dt = f.at(0, 25 * i + 4)
        f.log("nginx_error", dt, f_nginx_err(dt, "error", 902, 9700 + i,
              'payments.internal.example.test could not be resolved (2: Server failure)',
              client=f"10.0.3.{70 + i}", request="POST /api/checkout HTTP/1.1"), ev=(i == 0))
        f.log("nginx_access", dt, f_access(dt, f"10.0.3.{70 + i}", "POST", "/api/checkout", 502, 157, 5.002, "-"))
    return f


def upstream_dependency_down(rng, t0, v):
    f = Fault("upstream_dependency_down", "P2", t0)
    f.alert("PaymentGatewayErrors", "api-1", "shop-api", "critical",
            "Calls to paygate.example.test failing above 80%", 0, dependency="paygate")
    f.alert("CheckoutFailureRate", "api-1", "shop-api", "warning",
            "Checkout success rate below 40%", 2)
    f.metric("paygate_probe_success", {"target": "paygate.example.test"}, step(1, 0, 0))
    f.metric("checkout_success_ratio", {"service": "shop-api"}, ramp(0.98, 0.22, 0, 3))
    f.metric("node_cpu_busy_ratio", {"instance": "api-1"}, ramp(0.35, 0.37, -10, 10))
    f.metric("pg_connections_ratio", {"instance": "db-1"}, ramp(0.30, 0.34, -10, 10))
    for i in range(8):
        dt = f.at(0, 20 * i + 3)
        f.log("systemd", dt, f_sd(dt, "api-1", f"shop-api[812]",
              "payment gateway request failed: 503 Service Unavailable from https://paygate.example.test/v1/charges (attempt 3/3)"), ev=(i == 0))
        if i % 3 == 0:
            f.log("systemd", dt + timedelta(seconds=2), f_sd(dt, "api-1", "shop-api[812]",
                  "circuit breaker open for paygate: 20 failures in 60s"), ev=(i == 3))
        f.log("nginx_access", dt, f_access(dt, f"10.0.3.{80 + i}", "POST", "/api/checkout", 502, 157, 3.1 + rng.random(), "3.100"))
    return f


def network_loss_or_latency(rng, t0, v):
    f = Fault("network_loss_or_latency", "P2", t0)
    f.alert("PacketLossHigh", "api-1", "network", "warning",
            "Packet loss above 20% between api-1 and db-1", 0)
    f.alert("DbProbeLatencyHigh", "api-1", "shop-api", "warning",
            "Round trip to db-1 above 500 ms", 1)
    f.alert("ApiLatencyHigh", "api-1", "shop-api", "warning", "shop-api p95 latency above 3 seconds", 3)
    f.metric("network_packet_loss_ratio", {"path": "api-1->db-1"}, ramp(0.0, 0.34, -2, 3))
    f.metric("network_rtt_ms", {"path": "api-1->db-1"}, ramp(0.6, 820, -2, 3))
    f.metric("node_cpu_busy_ratio", {"instance": "db-1"}, ramp(0.27, 0.29, -10, 10))
    f.metric("http_request_p95_seconds", {"service": "shop-api"}, ramp(0.2, 4.4, -2, 5))
    f.log("systemd", f.at(-1, 10), f_sd(f.at(-1, 10), "api-1", "kernel",
          "NETDEV WATCHDOG: eth0 (ena): transmit queue 0 timed out"), ev=True)
    f.log("systemd", f.at(-1, 12), f_sd(f.at(-1, 12), "api-1", "systemd-networkd[501]", "eth0: Lost carrier"))
    f.log("systemd", f.at(-1, 18), f_sd(f.at(-1, 18), "api-1", "systemd-networkd[501]", "eth0: Gained carrier"))
    for i in range(6):
        dt = f.at(0, 22 * i + 2)
        f.log("postgres", dt, f_pg(dt, 7000 + i, "LOG",
              "could not receive data from client: Connection timed out", who=""), ev=(i == 0))
        f.log("postgres", dt + timedelta(seconds=1), f_pg(dt, 7000 + i, "LOG",
              "unexpected EOF on client connection with an open transaction"), ev=(i == 1))
    for i in range(8):
        dt = f.at(1, 12 * i)
        f.log("nginx_access", dt, f_access(dt, f"10.0.3.{90 + i}", "GET", "/api/orders", 200, 3310, 3.4 + rng.random() * 2, "3.350"))
    return f


def cache_down(rng, t0, v):
    f = Fault("cache_down", "P2" if v == 0 else "P3", t0)
    f.alert("RedisDown", "cache-1", "redis", "critical", "Redis on cache-1 is down", 0)
    f.alert("ApiLatencyHigh", "api-1", "shop-api", "warning", "shop-api p95 latency above 2 seconds", 2)
    f.alert("PostgresLoadHigh", "db-1", "postgres", "warning", "PostgreSQL CPU above 80%", 4)
    f.metric("redis_up", {"instance": "cache-1"}, step(1, 0, 0))
    f.metric("http_request_p95_seconds", {"service": "shop-api"}, ramp(0.18, 2.6, 0, 3))
    f.metric("node_cpu_busy_ratio", {"instance": "db-1"}, ramp(0.30, 0.86, 0, 4))
    f.metric("node_memory_available_ratio", {"instance": "cache-1"}, lambda m: 0.46)
    f.log("systemd", f.at(-0.2, 5), f_sd(f.at(-0.2, 5), "cache-1", "systemd[1]",
          "redis-server.service: Main process exited, code=exited, status=1/FAILURE"), ev=True)
    f.log("systemd", f.at(-0.2, 6), f_sd(f.at(-0.2, 6), "cache-1", "redis-server[1402]",
          "# Can't open the append only file: Permission denied"), ev=True)
    f.log("systemd", f.at(-0.2, 7), f_sd(f.at(-0.2, 7), "cache-1", "systemd[1]",
          "redis-server.service: Start request repeated too quickly."))
    for i in range(6):
        dt = f.at(0, 25 * i + 10)
        f.log("systemd", dt, f_sd(dt, "api-1", "shop-api[812]",
              "redis.exceptions.ConnectionError: Error 111 connecting to cache-1:6379. Connection refused."), ev=(i == 0))
        f.log("postgres", dt, f_pg(dt, 7400 + i, "LOG",
              "duration: 1840.115 ms  statement: SELECT * FROM products WHERE category_id = 12 ORDER BY popularity DESC LIMIT 50"))
        f.log("nginx_access", dt, f_access(dt, f"10.0.3.{20 + i}", "GET", "/api/products", 200, 51230, 2.2 + rng.random(), "2.150"))
    return f


def scheduled_job_overload(rng, t0, v):
    f = Fault("scheduled_job_overload", "P3", t0)
    f.alert("DbCpuHigh", "db-1", "postgres", "warning", "db-1 CPU above 90% for 10 minutes", 0)
    f.alert("SlowQueries", "db-1", "postgres", "warning", "More than 10 queries slower than 30 seconds", 2)
    f.alert("CheckoutSlow", "api-1", "shop-api", "warning", "Checkout p95 latency above 5 seconds", 4)
    f.changes.append({"time": f.at(-1440), "type": "config", "service": "report-batch",
                      "description": "Move report-batch.timer from 03:30 to %s to match new finance deadline" % f"{t0:%H:%M}",
                      "author": "finance-automation"})
    f.metric("node_cpu_busy_ratio", {"instance": "db-1"}, ramp(0.28, 0.97, 0, 3))
    f.metric("pg_slow_queries", {"instance": "db-1"}, ramp(0, 24, 1, 4))
    f.metric("http_request_p95_seconds", {"service": "shop-api"}, ramp(0.25, 5.8, 1, 5))
    f.log("systemd", f.at(0, 0), f_sd(f.at(0, 0), "db-1", "systemd[1]",
          "Started report-batch.service - Nightly sales report batch."), ev=True)
    f.log("systemd", f.at(0, 1), f_sd(f.at(0, 1), "db-1", "systemd[1]",
          "report-batch.timer: Triggering unit report-batch.service."))
    for i in range(5):
        dt = f.at(3 + i, 11)
        f.log("postgres", dt, f_pg(dt, 8200 + i, "LOG",
              f"duration: {41000 + i * 3300}.{300 + i} ms  statement: SELECT o.customer_id, sum(i.price * i.qty) FROM orders o JOIN order_items i ON i.order_id = o.id GROUP BY o.customer_id",
              who="reports@shopdb"), ev=(i == 0))
    for i in range(6):
        dt = f.at(4, 10 * i)
        f.log("nginx_access", dt, f_access(dt, f"10.0.3.{40 + i}", "POST", "/api/checkout", 200, 902, 5.5 + rng.random() * 2, "5.400"))
    return f


BUILDERS = {
    "disk_full": disk_full,
    "memory_exhaustion": memory_exhaustion,
    "cpu_saturation": cpu_saturation,
    "database_connections_exhausted": database_connections_exhausted,
    "database_locks": database_locks,
    "bad_deploy_or_config_change": bad_deploy_or_config_change,
    "certificate_expiry": certificate_expiry,
    "dns_failure": dns_failure,
    "upstream_dependency_down": upstream_dependency_down,
    "network_loss_or_latency": network_loss_or_latency,
    "cache_down": cache_down,
    "scheduled_job_overload": scheduled_job_overload,
}

# ---------------------------------------------------------------- unrelated alerts
NOISE = [
    ("NtpOffsetMinor", "staging-1", "chrony", "info", "Clock offset on staging-1 is 38 ms", "node_ntp_offset_ms", {"instance": "staging-1"}, 38),
    ("ArchiveVolumeFilling", "backup-1", "backup", "warning", "Volume /srv/archive on backup-1 is 71% full and growing 0.4% a day", "node_filesystem_avail_ratio", {"instance": "backup-1", "mountpoint": "/srv/archive"}, 0.29),
    ("StagingScrapeFlapping", "staging-1", "prometheus", "info", "Scrape target staging-1:9100 flapped twice in an hour", "up", {"instance": "staging-1:9100"}, 1),
    ("ContainerRestartedOnce", "tools-1", "grafana", "info", "Container grafana restarted once in the last hour", "container_restarts_total", {"container": "grafana"}, 1),
    ("SslCertExpiresSoon", "mail-1", "postfix", "warning", "Certificate mail.example.test expires in 38 days", "probe_ssl_cert_days_left", {"domain": "mail.example.test"}, 38),
    ("LowSwapUsage", "tools-1", "node", "info", "Swap usage on tools-1 at 12%", "node_swap_used_ratio", {"instance": "tools-1"}, 0.12),
    ("JobRunLate", "tools-1", "cron", "info", "Weekly log-cleanup job started 4 minutes late", "job_start_delay_seconds", {"job": "log-cleanup"}, 240),
    ("IcmpProbeSlowStaging", "probe-1", "blackbox", "info", "Staging gateway ping round trip at 38 ms", "probe_icmp_duration_ms", {"target": "staging-gw"}, 38),
]

NOISE_LOG = {
    "NtpOffsetMinor": ("staging-1", "chronyd[601]", "Selected source 10.0.0.1 (ntp.internal.example.test)"),
    "ArchiveVolumeFilling": ("backup-1", "backup-rotate[2110]", "archive rotation kept 14 daily snapshots; volume at 71%"),
    "StagingScrapeFlapping": ("staging-1", "node_exporter[455]", "caller=collector.go msg=\"collector took longer than expected\" collector=filesystem"),
    "ContainerRestartedOnce": ("tools-1", "dockerd[880]", "container grafana restarted by user (docker restart grafana)"),
    "SslCertExpiresSoon": ("mail-1", "certbot[1500]", "Certificate mail.example.test not yet due for renewal; 38 days remain"),
    "LowSwapUsage": ("tools-1", "kernel", "swapped 12% of idle pages to disk; no memory pressure"),
    "JobRunLate": ("tools-1", "systemd[1]", "log-cleanup.timer: Triggering unit log-cleanup.service (delayed by RandomizedDelaySec)."),
    "IcmpProbeSlowStaging": ("probe-1", "blackbox_exporter[390]", "probe to staging-gw succeeded in 38 ms"),
}

# ---------------------------------------------------------------- scenarios
# (id, split, [(cause, variant)], hour:minute onset, noise count)
S = [
    # dev: 10 incidents, 12 faults (every cause once), 2 with two faults
    ("dev-01", "dev", [("disk_full", 0)], (3, 12), 2),
    ("dev-02", "dev", [("memory_exhaustion", 0)], (14, 40), 1),
    ("dev-03", "dev", [("cpu_saturation", 0)], (10, 5), 3),
    ("dev-04", "dev", [("database_connections_exhausted", 0)], (9, 20), 2),
    ("dev-05", "dev", [("database_locks", 0)], (16, 31), 1),
    ("dev-06", "dev", [("bad_deploy_or_config_change", 0)], (11, 2), 4),
    ("dev-07", "dev", [("certificate_expiry", 0)], (0, 3), 2),
    ("dev-08", "dev", [("dns_failure", 0), ("scheduled_job_overload", 0)], (2, 15), 1),
    ("dev-09", "dev", [("upstream_dependency_down", 0), ("cache_down", 0)], (13, 8), 2),
    ("dev-10", "dev", [("network_loss_or_latency", 0)], (21, 47), 3),
    # test: 15 incidents, 17 faults, 2 with two faults
    ("test-01", "test", [("memory_exhaustion", 1)], (4, 18), 1),
    ("test-02", "test", [("disk_full", 1)], (15, 22), 2),
    ("test-03", "test", [("database_locks", 0)], (12, 44), 3),
    ("test-04", "test", [("cache_down", 1)], (8, 6), 2),
    ("test-05", "test", [("bad_deploy_or_config_change", 1)], (17, 55), 1),
    ("test-06", "test", [("scheduled_job_overload", 0)], (2, 0), 4),
    ("test-07", "test", [("cpu_saturation", 1)], (19, 12), 2),
    ("test-08", "test", [("certificate_expiry", 1)], (7, 31), 1),
    ("test-09", "test", [("dns_failure", 0)], (22, 9), 2),
    ("test-10", "test", [("upstream_dependency_down", 0)], (10, 50), 3),
    ("test-11", "test", [("database_connections_exhausted", 1)], (1, 26), 1),
    ("test-12", "test", [("network_loss_or_latency", 0)], (5, 38), 2),
    ("test-13", "test", [("memory_exhaustion", 0), ("database_locks", 0)], (14, 3), 1),
    ("test-14", "test", [("cpu_saturation", 0), ("certificate_expiry", 0)], (18, 27), 2),
    ("test-15", "test", [("bad_deploy_or_config_change", 0)], (13, 36), 3),
]

SEV_ORDER = ["P1", "P2", "P3", "P4"]


def fingerprint(labels):
    raw = json.dumps(labels, sort_keys=True)
    return hashlib.sha1(raw.encode()).hexdigest()[:16]


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def baseline_logs(rng, t0):
    out = defaultdict(list)
    n = 70
    for i in range(n):
        dt = t0 - timedelta(minutes=BEFORE_MIN) + timedelta(seconds=rng.randint(0, (BEFORE_MIN + AFTER_MIN) * 60))
        ip = f"10.0.3.{rng.randint(10, 99)}"
        path = rng.choice(["/", "/api/products", "/api/cart", "/api/orders", "/static/app.js", "/api/products/1042"])
        status = rng.choices([200, 304, 404], [88, 8, 4])[0]
        rt = 0.01 + rng.random() * 0.15
        out["nginx_access"].append((dt, f_access(dt, ip, "GET", path, status, rng.randint(300, 9000), rt, f"{rt - 0.002:.3f}")))
    for i in range(2):
        dt = t0 - timedelta(minutes=BEFORE_MIN) + timedelta(minutes=i * 23 + 5, seconds=rng.randint(0, 59))
        out["nginx_error"].append((dt, f_nginx_err(dt, "warn", 902, 100 + i,
            "a client request body is buffered to a temporary file /var/lib/nginx/body/0000000011",
            client=f"10.0.3.{rng.randint(10, 99)}", request="POST /api/cart HTTP/1.1")))
    for i in range(6):
        dt = t0 - timedelta(minutes=BEFORE_MIN) + timedelta(minutes=i * 11, seconds=rng.randint(0, 59))
        out["postgres"].append((dt, f_pg(dt, 1100 + i, "LOG", "checkpoint starting: time", who="")))
        dt2 = dt + timedelta(seconds=31)
        out["postgres"].append((dt2, f_pg(dt2, 1100 + i, "LOG", "checkpoint complete: wrote 412 buffers (2.5%); write=30.012 s, sync=0.004 s", who="")))
    for i in range(3):
        dt = t0 - timedelta(minutes=BEFORE_MIN) + timedelta(minutes=i * 17, seconds=rng.randint(0, 59))
        out["systemd"].append((dt, f_sd(dt, "db-1", "systemd[1]", "Started logrotate.service - Rotate log files.")))
    return out


def build_incident(spec):
    iid, split, faults, (hh, mm), noise_n = spec
    seed = int(hashlib.sha1(iid.encode()).hexdigest()[:8], 16)
    rng = random.Random(seed)
    day = 3 + int(iid[-2:]) + (10 if split == "test" else 0)
    t0 = datetime(2026, 11, day, hh, mm, 0, tzinfo=UTC)
    built = []
    for k, (cause, v) in enumerate(faults):
        ft0 = t0 + timedelta(minutes=2 * k)
        built.append(BUILDERS[cause](rng, ft0, v))

    logs = baseline_logs(rng, t0)
    metrics_defs, changes, alerts, groups = [], [], [], []
    for f in built:
        for kind, rows in f.logs.items():
            logs[kind].extend(rows)
        metrics_defs.extend(f.metrics)
        changes.extend(f.changes)
        fps = []
        for a in f.alerts:
            alerts.append(a)
            a["fingerprint"] = fingerprint({**a["labels"], "startsAt": iso(a["startsAt"])})
            fps.append(a["fingerprint"])
        groups.append({
            "alerts": fps,
            "cause": f.cause,
            "severity": f.severity,
            "evidence": f.evidence,
        })

    unrelated = []
    for name, host, svc, sev, summary, mname, mlabels, mval in rng.sample(NOISE, noise_n):
        a = {"labels": {"alertname": name, "instance": host, "service": svc, "severity": sev},
             "summary": summary, "startsAt": t0 + timedelta(minutes=rng.randint(-6, 4))}
        a["fingerprint"] = fingerprint({**a["labels"], "startsAt": iso(a["startsAt"])})
        alerts.append(a)
        unrelated.append(a["fingerprint"])
        metrics_defs.append((mname, mlabels, lambda m, v=mval: v))
        nh, nu, nm = NOISE_LOG[name]
        ndt = a["startsAt"] - timedelta(minutes=1)
        logs["systemd"].append((ndt, f_sd(ndt, nh, nu, nm)))

    # changes: harmless decoys so the change list is never empty or a giveaway
    decoys = [
        ("config", "prometheus", "Add scrape job for staging-1", "a.kaya"),
        ("deploy", "docs-site", "Deploy docs-site v0.9.4", "pipeline"),
        ("config", "grafana", "Update dashboard folder permissions", "a.kaya"),
        ("deploy", "backup-agent", "Upgrade backup-agent to 3.2.1", "pipeline"),
    ]
    for ctype, svc, desc, who in rng.sample(decoys, 2):
        changes.append({"time": t0 - timedelta(hours=rng.randint(5, 70), minutes=rng.randint(0, 59)),
                        "type": ctype, "service": svc, "description": desc, "author": who})

    alerts.sort(key=lambda a: (a["startsAt"], a["fingerprint"]))
    ordered_fps = [a["fingerprint"] for a in alerts]
    webhook = {
        "version": "4",
        "groupKey": f'{{}}:{{severity=~"critical|warning|info"}}',
        "truncatedAlerts": 0,
        "status": "firing",
        "receiver": "ops-triage",
        "groupLabels": {},
        "commonLabels": {},
        "commonAnnotations": {},
        "externalURL": "http://alertmanager.example.test:9093",
        "alerts": [
            {
                "status": "firing",
                "labels": a["labels"],
                "annotations": {"summary": a["summary"]},
                "startsAt": iso(a["startsAt"]),
                "endsAt": "0001-01-01T00:00:00Z",
                "generatorURL": "http://prometheus.example.test:9090/graph?g0.expr=" + a["labels"]["alertname"],
                "fingerprint": a["fingerprint"],
            }
            for a in alerts
        ],
    }

    series = []
    start = t0 - timedelta(minutes=BEFORE_MIN)
    for name, labels, fn in metrics_defs:
        pts = []
        for k in range(0, (BEFORE_MIN + AFTER_MIN) // STEP_MIN + 1):
            dt = start + timedelta(minutes=k * STEP_MIN)
            minutes = (dt - t0).total_seconds() / 60
            val = fn(minutes)
            jitter = 1 + (rng.random() - 0.5) * 0.02
            pts.append([int(dt.timestamp()), round(val * jitter, 4)])
        series.append({"metric": name, "labels": labels, "values": pts})
    metrics = {"step_seconds": STEP_MIN * 60, "series": series}

    changes.sort(key=lambda c: c["time"])
    changes_json = [{**c, "time": iso(c["time"])} for c in changes]

    truth = {
        "id": iid,
        "split": split,
        "groups": groups,
        "unrelated_alerts": unrelated,
    }
    for g in truth["groups"]:
        g["alerts"] = [fp for fp in ordered_fps if fp in g["alerts"]]

    return iid, split, webhook, logs, metrics, changes_json, truth


def write(iid, split, webhook, logs, metrics, changes, truth):
    d = OUT / split / iid
    (d / "logs").mkdir(parents=True)
    dump = lambda p, o: (d / p).write_text(json.dumps(o, indent=2) + "\n", encoding="utf-8", newline="\n")
    dump("alerts.json", webhook)
    dump("metrics.json", metrics)
    dump("changes.json", changes)
    dump("truth.json", truth)
    for kind, rel in LOG_FILES.items():
        rows = sorted(logs.get(kind, []), key=lambda r: (r[0], r[1]))
        (d / rel).write_text("\n".join(l for _, l in rows) + "\n", encoding="utf-8", newline="\n")


def main():
    # Clear only the split folders this script writes. Other folders under
    # incidents/, such as the hand-written incidents/work/, may hold work that
    # exists nowhere else until it is committed.
    for split in sorted({spec[1] for spec in S}):
        if (OUT / split).exists():
            shutil.rmtree(OUT / split)
    for spec in S:
        write(*build_incident(spec))
    print(f"wrote {len(S)} incidents to {OUT}")


if __name__ == "__main__":
    main()
