# Stage 1: S3 and IAM

## What was built
- Bucket `files`; upload and download verified identical.
- `worker-role` with `trust.json` (Lambda may assume it) and `policy-worker.json`
  (read `uploads/*`, write `thumbs/*`). `setup.ps1` rebuilds all of it after a LocalStack restart.

## Known limit: IAM is not enforced here
LocalStack accepted the role and policy but did not enforce them. With `ENFORCE_IAM=1` set,
a user with no policy could still write to S3 and list SQS queues, and `worker-role` could
write to `uploads/`. The log shows a `freemium` licence, and the docs list enforcement under
paid plans (inferred, not confirmed). `simulate-principal-policy` was also unreliable
(it denied the allowed `thumbs/` write). The policy was verified by review only.
Check enforcement on real AWS before claiming it works.

## Interview questions
1. What is least privilege, and how does `worker-role`'s policy apply it?
2. What is the difference between a trust policy and a permissions policy?
3. S3 has no folders. What is a key, and why does `uploads/{user_id}/{file_id}` keep users apart?
