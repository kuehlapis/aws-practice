import uuid

import boto3

from src.history import counts


def test_counts_group_by_user_and_status():
    table = boto3.resource("dynamodb").Table("files")
    prefix = f"hist-{uuid.uuid4().hex[:6]}-"
    rows = [("a", "done"), ("a", "done"), ("a", "failed"), ("b", "pending")]
    for user, status in rows:
        table.put_item(
            Item={
                "user_id": prefix + user,
                "file_id": uuid.uuid4().hex,
                "status": status,
            }
        )
    assert counts(prefix) == {
        (prefix + "a", "done"): 2,
        (prefix + "a", "failed"): 1,
        (prefix + "b", "pending"): 1,
    }
