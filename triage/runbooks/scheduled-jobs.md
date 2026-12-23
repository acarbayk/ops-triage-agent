Scheduled jobs

Symptoms: a cron or timer unit starting at the same minute every day, load or database use peaking at that minute and settling afterwards, slow responses only during the job.
Checks: timer and cron entries in systemd logs, job duration and overlap with business hours.
Severity: P3 when the impact is a slowdown with a workaround.
First actions: move or throttle the job, limit its parallelism.
