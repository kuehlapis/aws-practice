# File processing service on LocalStack: design

## Intent
Learn the commonly needed AWS skills hands-on, for a job and interviews.

## Goals
- A user uploads a file, it is processed in the background, and they can check status and get the result.
- Simulate many users at the same time.
- The learner types the code; Claude explains and reviews. Each stage ends with interview questions.

## Non-goals
Web frontend, real login system, VPC/EC2/containers/RDS (a possible second project).

## Anti-goals
Claude writing everything. Presenting local load results as real AWS performance.

## Multiple users
A Python script acts as N users (start with 10, then 100) uploading concurrently. User identity is a made-up user ID, which is not real authentication.
It passes when every upload ends as "done" or "failed" (none lost or stuck), each user sees only their own files through the API, a redelivered message causes no duplicate result, and bad files reach the dead-letter queue.

## Processing
Images are resized to a thumbnail. Anything else is marked "failed".

## Stages
| Stage | Build | Done when |
|---|---|---|
| 0. Setup | LocalStack, CLI, Python | `aws s3 ls` works locally |
| 1. Basics | S3, IAM | a file round-trips; you can explain the policy |
| 2. Backend | API Gateway, Lambda, DynamoDB | a user gets an upload link and checks status |
| 3. Async | SQS, SNS, dead-letter queue, simulator | the multiple-users test passes with 10 users |
| 4. DevOps | Terraform, CloudWatch logs, CI | one command rebuilds; CI runs the tests |
| 5. Load and data | 100 users, tune concurrency, query history | a before/after table exists |

## Constraints
- Windows 11; Docker and AWS CLI installed.
- LocalStack needs an auth token (free Hobby plan, non-commercial), never committed.
- Which services and limits Hobby includes is unconfirmed; check before each stage.
- Local IAM may not enforce permissions like real AWS; verify in stage 1.

## Approaches
One growing project (chosen), service drills, or interview questions first.

## Claude's calls (correct any of these)
Thumbnails as the processing task, 10 then 100 users, Python and Terraform, no prior AWS experience, no deadline, one repo folder per stage.

## Left to the planner
Exact exercises, file layout, load script details.
