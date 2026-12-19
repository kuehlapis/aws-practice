# Stage 5: Terraform, logs, CI

## What was built
- `infra/*.tf`: all 25 resources, one file per concern: `storage.tf` (bucket, table), `messaging.tf` (queues,
  notification, topic), `iam.tf` (roles, policies), `logs.tf`, `lambda.tf` (functions, queue trigger), `api.tf`
  (API Gateway), plus `versions.tf`, `provider.tf`, `outputs.tf`. `infra/build.sh` builds the worker package.
- Rebuild from empty: `docker compose down && docker compose up -d`, `sh infra/build.sh`,
  then `terraform -chdir=infra init` and `apply`. A second `plan` shows no changes.
- The worker logs one JSON line per outcome with `user_id` and `file_id`; log groups keep 14 days.
- CI runs ruff, applies Terraform to a fresh LocalStack, checks the second plan is empty, then runs pytest.

## Things learned
- The API deployment's `triggers` hashed attributes that change after the first apply, so every plan wanted a redeploy.
  Hash stable inputs only.
- LocalStack ignores CloudWatch JSON filter patterns; fetch the lines and filter them yourself.
- Git Bash rewrites `/aws/lambda/x` into a Windows path; set `MSYS_NO_PATHCONV=1`.
- Terraform state (`*.tfstate`) is not committed. In a team it lives in a shared, locked backend (S3 with locking).
- Provider endpoint overrides are LocalStack-only; delete them for real AWS.

## Interview questions
1. What does `terraform plan` compare, and why check that a second plan is empty?
2. Where should Terraform state live for a team, and what goes wrong if two people apply at once?
3. How would you find why one particular upload failed using only the logs?
