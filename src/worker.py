import io
import json
import logging
import os
from urllib.parse import unquote_plus

import boto3
from botocore.exceptions import ClientError
from PIL import Image

BUCKET = "files"
TOPIC_ARN = os.environ.get("TOPIC_ARN", "arn:aws:sns:us-east-1:000000000000:file-done")
MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 25_000_000  # rejects decompression bombs before decoding
THUMB_SIZE = (128, 128)

logger = logging.getLogger()
logger.setLevel(logging.INFO)  # Lambda's default level hides info lines

table = boto3.resource("dynamodb").Table("files")
s3 = boto3.client("s3")
sns = boto3.client("sns")


class ProcessingError(Exception):
    pass


def handler(event: dict, context) -> None:
    for message in event["Records"]:
        # S3's setup message has no "Records"; it is skipped.
        for record in json.loads(message["body"]).get("Records", []):
            _process(unquote_plus(record["s3"]["object"]["key"]))


def _process(key: str) -> None:
    parts = key.split("/")
    if len(parts) != 3 or parts[0] != "uploads":
        raise ProcessingError(f"unexpected key: {key}")
    _, user_id, file_id = parts
    item_key = {"user_id": user_id, "file_id": file_id}

    item = table.get_item(Key=item_key).get("Item")
    if item is None:
        raise ProcessingError(f"no record for {key}")
    if item["status"] == "done":  # redelivered message: nothing to do
        return

    try:
        thumb = _make_thumbnail(key)
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        _set_status(item_key, "failed")
        logger.warning(json.dumps({"event": "failed", **item_key, "reason": str(exc)}))
        raise ProcessingError(f"{key}: {exc}") from exc

    s3.put_object(Bucket=BUCKET, Key=f"thumbs/{user_id}/{file_id}.png", Body=thumb)
    if _set_status(item_key, "done"):
        logger.info(json.dumps({"event": "done", **item_key}))
        sns.publish(
            TopicArn=TOPIC_ARN,
            Message=json.dumps({**item_key, "status": "done"}),
        )


def _make_thumbnail(key: str) -> bytes:
    if s3.head_object(Bucket=BUCKET, Key=key)["ContentLength"] > MAX_BYTES:
        raise ValueError("file too large")
    data = s3.get_object(Bucket=BUCKET, Key=key)["Body"].read()
    image = Image.open(io.BytesIO(data))  # raises OSError for non-images
    if image.width * image.height > MAX_PIXELS:
        raise ValueError("image dimensions too large")
    image = image.convert("RGBA")
    image.thumbnail(THUMB_SIZE)
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def _set_status(item_key: dict, status: str) -> bool:
    """Set status unless the file is already done. False means it was already done."""
    try:
        table.update_item(
            Key=item_key,
            UpdateExpression="SET #s = :s",
            ConditionExpression="attribute_exists(user_id) AND #s <> :done",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={":s": status, ":done": "done"},
        )
        return True
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise
