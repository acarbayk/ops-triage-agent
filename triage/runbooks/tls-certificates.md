TLS certificates

Symptoms: 'certificate has expired', 'SSL_do_handshake() failed', clients refusing connections, an expiry alert firing before the failures.
Checks: certificate not-after date, renewal job logs, which hostname is affected.
Severity: P1 for the public site, P3 for internal tools.
First actions: renew and reload the certificate, then fix the renewal automation.
