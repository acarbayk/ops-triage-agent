Deploys and configuration changes

Symptoms: errors that start within minutes of a deploy or config change, new error text in application or nginx logs, a version number changing right before the first alert.
Checks: recent_changes for the affected service; compare the time of the change with the first alert.
Severity: follows the customer impact; a failing checkout is P1.
First actions: roll back the change, then diagnose.
