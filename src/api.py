import json
import os
import re
import uuid

import boto3

BUCKET = "files"
table = boto3.resource("dynamodb").Table("files")
# Inside Lambda the default endpoint is a Docker-internal address the user cannot reach,
# so presigned links are built against a public one. Unset on real AWS.
s3 = boto3.client("s3", endpoint_url=os.environ.get("PUBLIC_S3_ENDPOINT"))
# The user id becomes part of the S3 key, so allow only safe characters.
USER_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")


def _response(status: int, body: dict) -> dict:
    return {"statusCode": status, "body": json.dumps(body)}


def handler(event: dict, context) -> dict:
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    user_id = headers.get("x-user-id") or ""
    if not USER_ID.fullmatch(user_id):
        return _response(400, {"error": "missing or invalid x-user-id"})

    method, path = event["httpMethod"], event["path"]

    if method == "POST" and path == "/files":
        file_id = str(uuid.uuid4())
        table.put_item(
            Item={"user_id": user_id, "file_id": file_id, "status": "pending"}
        )
        url = s3.generate_presigned_url(
            "put_object",
            Params={"Bucket": BUCKET, "Key": f"uploads/{user_id}/{file_id}"},
            ExpiresIn=300,
        )
        return _response(201, {"file_id": file_id, "upload_url": url})

    if method == "GET" and path.startswith("/files/"):
        file_id = (event.get("pathParameters") or {}).get("file_id")
        item = (
            table.get_item(Key={"user_id": user_id, "file_id": file_id}).get("Item")
            if file_id
            else None
        )
        if not item:
            return _response(404, {"error": "not found"})
        return _response(200, {"file_id": file_id, "status": item["status"]})

    return _response(404, {"error": "not found"})
