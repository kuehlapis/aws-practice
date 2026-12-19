# ---------- messaging ----------
resource "aws_sqs_queue" "uploads_dlq" {
  name                      = "uploads-dlq"
  message_retention_seconds = 1209600 # 14 days, to leave time to investigate
}

resource "aws_sqs_queue" "uploads" {
  name                       = "uploads"
  visibility_timeout_seconds = 180 # 6 x the worker's 30 s timeout
  message_retention_seconds  = 345600
  receive_wait_time_seconds  = 20 # long polling

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.uploads_dlq.arn
    maxReceiveCount     = 3
  })

  # Only our bucket, in our account, may put messages here.
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "s3.amazonaws.com" }
      Action    = "sqs:SendMessage"
      Resource  = "arn:aws:sqs:${local.region}:${local.account_id}:uploads"
      Condition = {
        ArnLike      = { "aws:SourceArn" = aws_s3_bucket.files.arn }
        StringEquals = { "aws:SourceAccount" = local.account_id }
      }
    }]
  })
}

resource "aws_s3_bucket_notification" "uploads" {
  bucket = aws_s3_bucket.files.id

  queue {
    queue_arn     = aws_sqs_queue.uploads.arn
    events        = ["s3:ObjectCreated:*"]
    filter_prefix = "uploads/" # thumbnails go to thumbs/, so there is no loop
  }
}

resource "aws_sns_topic" "file_done" {
  name = "file-done"
}
