# ---------- functions ----------
data "archive_file" "api" {
  type        = "zip"
  source_file = "${path.module}/../src/api.py"
  output_path = "${path.module}/../build/api.zip"
}

# build/worker holds worker.py plus Pillow for Linux; infra/build.sh creates it.
data "archive_file" "worker" {
  type        = "zip"
  source_dir  = "${path.module}/../build/worker"
  output_path = "${path.module}/../build/worker.zip"
}

resource "aws_lambda_function" "api" {
  function_name    = "api"
  role             = aws_iam_role.api.arn
  runtime          = "python3.12"
  handler          = "api.handler"
  filename         = data.archive_file.api.output_path
  source_code_hash = data.archive_file.api.output_base64sha256
  timeout          = 10

  environment {
    variables = { PUBLIC_S3_ENDPOINT = "http://localhost:4566" } # unset on real AWS
  }

  depends_on = [aws_cloudwatch_log_group.api]
}

resource "aws_lambda_function" "worker" {
  function_name    = "worker"
  role             = aws_iam_role.worker.arn
  runtime          = "python3.12"
  handler          = "worker.handler"
  filename         = data.archive_file.worker.output_path
  source_code_hash = data.archive_file.worker.output_base64sha256
  timeout          = 30
  memory_size      = 512

  depends_on = [aws_cloudwatch_log_group.worker]
}

resource "aws_lambda_event_source_mapping" "worker" {
  event_source_arn = aws_sqs_queue.uploads.arn
  function_name    = aws_lambda_function.worker.arn
  batch_size       = 1
}
