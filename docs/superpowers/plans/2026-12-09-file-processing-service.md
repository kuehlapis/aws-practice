# File Processing Service Implementation Plan

> **Executor: the learner.** They type the commands and code; Claude explains and reviews. Do not hand tasks to subagents. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Users upload images, get thumbnails and check status, on LocalStack, with many users at once.

**Architecture:** API Lambda records the file and returns a presigned S3 upload link. S3 notifies SQS, a worker Lambda makes the thumbnail, updates DynamoDB and publishes to SNS. Stages 1-3 are built by CLI; stage 4 rebuilds them in Terraform.

**Tech Stack:** Docker Compose, AWS CLI v2, Python 3.12, boto3, Pillow, pytest, Terraform, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-03-aws-localstack-learning-design.md`

## Global Constraints
- The LocalStack auth token lives only in `.env` (already gitignored) or a CI secret.
- Environment: `AWS_ENDPOINT_URL=http://localhost:4566`, key and secret `test`, region `us-east-1`.
- Names: bucket `files`, table `files`, queues `uploads` and `uploads-dlq`, topic `file-done`, functions `api` and `worker`.
- S3 keys: `uploads/{user_id}/{file_id}` and `thumbs/{user_id}/{file_id}.png`.
- Table: partition key `user_id`, sort key `file_id`; `status` is `pending`, `done` or `failed`.
- Before each task, confirm its services work on the Hobby plan.
- Each task ends with a commit and 3 interview questions in `stages/<n>/README.md`.
- App code is in `src/` and tests in `tests/`, shared across stages; `stages/<n>/` holds notes and CLI scripts.

## Review Focus
1. File over 5 MB or with huge pixel dimensions: marked `failed`, worker does not crash repeatedly on memory.
2. Missing or odd `x-user-id` (empty, contains `/`): 400.
3. Link requested but nothing uploaded: stays `pending`, and the simulator does not count it as done.
4. Same message delivered twice: one thumbnail, one notification in the normal case.
5. Presigned link with a hostname your laptop cannot reach: check in Task 2.

---

### Task 0: Setup
**Files:** Create `compose.yaml`, `requirements.txt`, `stages/0/README.md`
- [ ] Create a free Hobby account; put `LOCALSTACK_AUTH_TOKEN=...` in `.env`.
- [ ] Write `compose.yaml`: image `localstack/localstack`, port `127.0.0.1:4566:4566`, token passed from `.env`, volume `/var/run/docker.sock` (Lambda needs it).
- [ ] Run `docker compose up -d`. Expected: `curl http://localhost:4566/_localstack/health` lists services.
- [ ] Set the environment variables above, run `aws s3 ls`. Expected: no error.
- [ ] Create `.venv`; `requirements.txt` has `boto3`, `pillow`, `pytest`; install.
- [ ] Commit.

### Task 1: S3 and IAM
**Files:** Create `stages/1/policy-worker.json`, `stages/1/setup.sh`, `stages/1/README.md`
- [ ] Create bucket `files`; upload and download one file. Expected: identical hashes.
- [ ] Write a policy allowing only `s3:GetObject` on `uploads/*` and `s3:PutObject` on `thumbs/*`; create role `worker-role` trusting Lambda.
- [ ] Try a disallowed action as that role. Record whether LocalStack blocks it. If it does not, note that IAM here is practice in writing policies only.
- [ ] Commit.

### Task 2: API
**Files:** Create `src/api.py`, `tests/test_api.py`, `stages/2/setup.sh`
**Produces:** `api.handler(event, context) -> dict`; `POST /files` returns 201 `{file_id, upload_url}`; `GET /files/{file_id}` returns 200 `{file_id, status}`; user comes from header `x-user-id`.
- [ ] Write tests (run against LocalStack):
  - `test_create_returns_link_and_pending`: POST is 201, GET status `pending`.
  - `test_other_user_gets_404`: `alice` creates, `bob` GETs, 404.
  - `test_bad_user_id_400`: header missing, `""` and `a/b` each give 400.
- [ ] Run `pytest tests/test_api.py`. Expected: FAIL.
- [ ] Create the table, implement the handler, deploy the Lambda behind API Gateway.
- [ ] Run tests, expected PASS. Then `curl -T photo.jpg "<upload_url>"`, expected 200.
- [ ] Commit.

### Task 3: Worker and queues
**Files:** Create `src/worker.py`, `tests/test_worker.py`, `stages/3/setup.sh`
**Consumes:** table, keys and `POST /files` from Task 2.
**Produces:** `worker.handler(event, context)`.
- [ ] Write tests:
  - `test_image_becomes_done`: status `done`, thumbnail at most 128x128.
  - `test_corrupt_file_failed_and_in_dlq`: status `failed`, message reaches `uploads-dlq`.
  - `test_oversize_failed`: over 5 MB is `failed`.
  - `test_redelivery_no_duplicate`: invoke handler twice with one event; one thumbnail, one SNS message (read through a test queue subscribed to `file-done`).
- [ ] Run, expected FAIL.
- [ ] Create queues (`maxReceiveCount` 3), S3 notification, topic; implement. Skip records already `done`.
- [ ] Package Pillow for Linux: `pip install --platform manylinux2014_x86_64 --only-binary=:all: --target build/worker pillow`.
- [ ] Run, expected PASS. Commit.

### Task 4: Many users
**Files:** Create `tests/simulate.py`
**Produces:** `python tests/simulate.py --users N` prints done, failed, stuck and seconds; exit code 1 on any failed check.
- [ ] Each user concurrently (`ThreadPoolExecutor`) uploads one good and one corrupt image, requests a third link without uploading, then polls for up to 120 s.
- [ ] Assert: every good file `done`, every corrupt one `failed`, the unused link `pending`, another user's `file_id` gives 404, DLQ count equals N.
- [ ] Purge the DLQ before each run. Run with `--users 10`. Expected: exit 0. Commit.

### Task 5: Terraform, logs, CI
**Files:** Create `infra/main.tf`, `.github/workflows/test.yml`; modify `.gitignore` (add `.terraform/`, `*.tfstate*`)
- [ ] Define everything from Tasks 1-3, with each function's role limited to what it uses.
- [ ] `docker compose down` then `up`, `terraform apply`, run all tests and the simulator. Expected: all pass.
- [ ] Make the worker log `user_id` and `file_id`; find a failure with `aws logs tail /aws/lambda/worker`.
- [ ] CI: start LocalStack with the token from a secret, apply, test. Check first that the Hobby plan allows CI use; if not, keep a local `check.sh` instead.
- [ ] Commit.

### Task 6: Load and history
**Files:** Create `src/history.py`, `stages/5/results.md`
- [ ] Run `--users 100`; record the numbers.
- [ ] Change one setting at a time (SQS batch size, worker memory, reserved concurrency); record each.
- [ ] `history.py` reads the table and prints counts per user and status. Use Athena instead only if the plan includes it.
- [ ] Commit.
