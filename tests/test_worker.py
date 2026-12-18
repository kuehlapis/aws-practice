import io
import json
import time
import uuid

import boto3
import pytest
from PIL import Image

from src.worker import ProcessingError, handler

BUCKET = "files"
TOPIC_ARN = "arn:aws:sns:us-east-1:000000000000:file-done"
table = boto3.resource("dynamodb").Table("files")
s3 = boto3.client("s3")
sqs = boto3.client("sqs")
sns = boto3.client("sns")


@pytest.fixture(scope="module")
def done_queue():
    """A queue subscribed to file-done, to see what was announced."""
    url = sqs.create_queue(QueueName="test-done")["QueueUrl"]
    arn = sqs.get_queue_attributes(QueueUrl=url, AttributeNames=["QueueArn"])[
        "Attributes"
    ]["QueueArn"]
    sns.subscribe(TopicArn=TOPIC_ARN, Protocol="sqs", Endpoint=arn)
    return url


def announcements(queue_url, file_id, wait=3):
    """Messages on the test queue that mention file_id."""
    found, deadline = [], time.time() + wait
    while time.time() < deadline:
        resp = sqs.receive_message(
            QueueUrl=queue_url, MaxNumberOfMessages=10, WaitTimeSeconds=1
        )
        for m in resp.get("Messages", []):
            if file_id in m["Body"]:
                found.append(m)
            sqs.delete_message(QueueUrl=queue_url, ReceiptHandle=m["ReceiptHandle"])
    return found


def png_bytes(size=(400, 300)):
    buf = io.BytesIO()
    Image.new("RGB", size, "red").save(buf, format="PNG")
    return buf.getvalue()


def new_upload(data: bytes):
    """Create a pending record and its uploaded object."""
    user_id, file_id = f"u-{uuid.uuid4().hex[:8]}", str(uuid.uuid4())
    table.put_item(Item={"user_id": user_id, "file_id": file_id, "status": "pending"})
    s3.put_object(Bucket=BUCKET, Key=f"uploads/{user_id}/{file_id}", Body=data)
    return user_id, file_id


def sqs_event(key):
    """What the worker receives: an SQS message whose body is an S3 notification."""
    body = {
        "Records": [{"eventName": "ObjectCreated:Put", "s3": {"object": {"key": key}}}]
    }
    return {"Records": [{"messageId": "m1", "body": json.dumps(body)}]}


def status_of(user_id, file_id):
    item = table.get_item(Key={"user_id": user_id, "file_id": file_id})["Item"]
    return item["status"]


def test_image_becomes_done(done_queue):
    user_id, file_id = new_upload(png_bytes())
    handler(sqs_event(f"uploads/{user_id}/{file_id}"), None)

    assert status_of(user_id, file_id) == "done"
    thumb = s3.get_object(Bucket=BUCKET, Key=f"thumbs/{user_id}/{file_id}.png")
    width, height = Image.open(io.BytesIO(thumb["Body"].read())).size
    assert max(width, height) <= 128


def test_corrupt_file_failed_and_raises():
    user_id, file_id = new_upload(b"this is not an image")
    # Raising leaves the message on the queue, so SQS retries it and finally moves
    # it to the dead-letter queue (checked end to end by the simulator, not here).
    with pytest.raises(ProcessingError):
        handler(sqs_event(f"uploads/{user_id}/{file_id}"), None)
    assert status_of(user_id, file_id) == "failed"


def test_oversize_failed_and_raises():
    user_id, file_id = new_upload(b"x" * (5 * 1024 * 1024 + 1))
    with pytest.raises(ProcessingError):
        handler(sqs_event(f"uploads/{user_id}/{file_id}"), None)
    assert status_of(user_id, file_id) == "failed"


def test_redelivery_no_duplicate(done_queue):
    user_id, file_id = new_upload(png_bytes())
    event = sqs_event(f"uploads/{user_id}/{file_id}")
    handler(event, None)
    handler(event, None)

    thumbs = s3.list_objects_v2(Bucket=BUCKET, Prefix=f"thumbs/{user_id}/")
    assert thumbs["KeyCount"] == 1
    assert len(announcements(done_queue, file_id)) == 1


def test_s3_test_event_ignored():
    body = {"Service": "Amazon S3", "Event": "s3:TestEvent", "Bucket": BUCKET}
    handler({"Records": [{"messageId": "m1", "body": json.dumps(body)}]}, None)


def test_key_with_url_encoding_is_decoded():
    # S3 notifications URL-encode keys, so the worker must decode them.
    user_id, file_id = new_upload(png_bytes())
    key = f"uploads/{user_id}/{file_id}".replace("-", "%2D")
    handler(sqs_event(key), None)
    assert status_of(user_id, file_id) == "done"
