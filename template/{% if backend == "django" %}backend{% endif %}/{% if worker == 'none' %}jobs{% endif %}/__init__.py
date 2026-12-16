"""Work that leaves the request: the Outbox, the scheduler and the heartbeat its probe reads.

One process, `manage.py run_scheduler`, runs the jobs and the Outbox dispatcher; a request only
writes an `OutboxEvent` row in its own transaction (`jobs.publisher.publish`).
"""
