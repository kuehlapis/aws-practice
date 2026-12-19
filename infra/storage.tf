# ---------- storage ----------
resource "aws_s3_bucket" "files" {
  bucket = "files"
}

resource "aws_dynamodb_table" "files" {
  name         = "files"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "user_id"
  range_key    = "file_id"

  attribute {
    name = "user_id"
    type = "S"
  }
  attribute {
    name = "file_id"
    type = "S"
  }
}
