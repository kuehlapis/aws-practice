# Stage 2: API (API Gateway, Lambda, DynamoDB)

## What was built
- DynamoDB table `files` (partition key `user_id`, sort key `file_id`), created by `setup.ps1`.
- `src/api.py`: `POST /files` returns a file id and a presigned S3 upload link; `GET /files/{file_id}` returns the status.
- `api-role` with `policy-api.json`, Lambda `api` (zip of `src/api.py`), REST API `files-api` stage `dev`
  (Lambda proxy integration). The API Gateway commands were run by hand and are not scripted; Terraform replaces them in Task 5.
- Tests in `tests/test_api.py` call the handler directly.

## Things learned
- Inside Lambda the S3 endpoint is a Docker-internal address, so presigned links were unreachable.
  Fixed with the `PUBLIC_S3_ENDPOINT` environment variable (unset on real AWS).
- The user id is validated with an allowlist because it becomes part of the S3 key.
- `x-user-id` is not authentication; anyone can claim any id.
- IAM is not enforced by LocalStack on this plan (see stage 1).

## Interview questions
1. Why does the client upload straight to S3 with a presigned URL instead of through the API?
2. Why is `user_id` the DynamoDB partition key, and what would a hot partition look like?
3. What does Lambda proxy integration pass to the function, and what must it return?
