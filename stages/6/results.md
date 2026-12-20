# Stage 6: load results and history

All runs: `uv run python tests/simulate.py --users N` on LocalStack on a Windows laptop.
Each user uploads one good image, one corrupt file, and asks for one unused link.

| Users | Result | Time | Notes |
|-------|--------|------|-------|
| 10 | all passed | 190 s | after the warm-up fix |
| 20 | all passed | 197 s | dead-letter queue 0 (not waited) |
| 40 | 25 users passed, 15 failed | n/a | every failure was `POST /files gave 504` |

## What broke at 40 users
The 504s come from the API Lambda's container failing to start in time inside LocalStack
("Timeout while starting up Lambda environment"). It happens on the very first request, so the
queue, worker and table were never involved. This is a limit of LocalStack on one laptop, not
of the design. On real AWS, Lambda scales out by itself. Provisioned concurrency would remove
cold starts if they mattered.

## Tuning experiment: SQS batch size 1 to 5 (20 users)
Result: worse. Several corrupt files were still `pending` after the 240 s poll window.
Likely cause (not fully traced): the worker raises `ProcessingError` for a bad file, which fails
the whole batch, so the good files in it are retried and the failed status arrives only after
the 180 s visibility timeout. Reverted to 1; the plan is clean again.

Proper fix if batching were wanted: return a partial batch response
(`ReportBatchItemFailures`) so only the failed message is retried. Not built.

Not tried: worker memory and reserved concurrency (the failures were in the API cold start, so
they would not have changed the 40-user result).

## History
`uv run python -m src.history [--prefix sim-]` prints file counts per user and status.
It scans the whole table, which is fine here and wrong at scale (use an index or Athena).

## Interview points
- Say where the limit is and why, not a made-up "100 users passed".
- Batching trades throughput for blast radius: one bad message must not retry good ones.
- Cold starts are the first scaling cost of Lambda; know provisioned concurrency.
