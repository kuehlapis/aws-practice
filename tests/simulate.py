"""Simulate many users at once against the deployed API.

Usage: uv run python tests/simulate.py --users 10 [--dlq-wait 480]
Each user uploads one good image and one corrupt file, and asks for a link
they never use. The run fails if any file ends in the wrong state.
"""

import argparse
import io
import json
import sys
import time
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor

import boto3
from PIL import Image

QUEUES = ("uploads", "uploads-dlq")
POLL_SECONDS = (
    240  # longer than the queue's 180 s visibility timeout, so one retry fits
)


def call(method, url, user, data=None):
    # 127.0.0.1, not localhost: on Windows "localhost" adds a ~2 s delay per request.
    url = url.replace("localhost", "127.0.0.1")
    req = urllib.request.Request(
        url, data=data, method=method, headers={"x-user-id": user}
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            body = resp.read()
            return resp.status, (json.loads(body) if body.startswith(b"{") else None)
    except urllib.error.HTTPError as exc:
        return exc.code, None


def find_api_base():
    apis = [
        a
        for a in boto3.client("apigateway").get_rest_apis()["items"]
        if a["name"] == "files-api"
    ]
    newest = max(apis, key=lambda a: a["createdDate"])
    return f"http://127.0.0.1:4566/restapis/{newest['id']}/dev/_user_request_"


def new_file(base, user, payload):
    """Request a link; upload payload to it unless payload is None. Returns file_id."""
    status, body = call("POST", f"{base}/files", user)
    if status != 201:
        raise RuntimeError(f"POST /files gave {status}")
    if payload is not None:
        put_status, _ = call("PUT", body["upload_url"], user, payload)
        if put_status != 200:
            raise RuntimeError(f"upload gave {put_status}")
    return body["file_id"]


def status_of(base, user, file_id):
    code, body = call("GET", f"{base}/files/{file_id}", user)
    return code, (body or {}).get("status")


def warm_up(base, users, good_png):
    """Start containers in growing batches; many cold starts at once time out."""
    size = 1
    while True:
        size = min(size, users)
        with ThreadPoolExecutor(size) as pool:
            ids = list(pool.map(lambda _: _try_new_file(base, good_png), range(size)))
        deadline = time.time() + 60
        while time.time() < deadline and not all(
            i is None or status_of(base, "warm-up", i)[1] == "done" for i in ids
        ):
            time.sleep(1)
        if size == users:
            return
        size *= 2


def _try_new_file(base, payload):
    try:
        return new_file(base, "warm-up", payload)
    except RuntimeError:
        return None


def one_user(base, run, i, good_png):
    user, stranger = f"sim-{run}-{i}", f"sim-{run}-{i}-other"
    result = {"user": user, "problems": []}
    try:
        good = new_file(base, user, good_png)
        bad = new_file(base, user, b"this is not an image")
        unused = new_file(base, user, None)
        deadline = time.time() + POLL_SECONDS
        while time.time() < deadline:
            got = (status_of(base, user, good)[1], status_of(base, user, bad)[1])
            if got == ("done", "failed"):
                break
            time.sleep(1)
        expect = {
            "good": (good, "done"),
            "bad": (bad, "failed"),
            "unused": (unused, "pending"),
        }
        for name, (file_id, want) in expect.items():
            code, got = status_of(base, user, file_id)
            if (code, got) != (200, want):
                result["problems"].append(f"{name}: wanted {want}, got {code}/{got}")
        if status_of(base, stranger, good)[0] != 404:
            result["problems"].append("another user could see this file")
    except Exception as exc:  # report any failure as a problem for this user
        result["problems"].append(f"error: {exc}")
    return result


def queue_depth(sqs, name):
    url = sqs.get_queue_url(QueueName=name)["QueueUrl"]
    attrs = sqs.get_queue_attributes(QueueUrl=url, AttributeNames=["All"])["Attributes"]
    return int(attrs["ApproximateNumberOfMessages"]) + int(
        attrs["ApproximateNumberOfMessagesNotVisible"]
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--users", type=int, default=10)
    parser.add_argument(
        "--dlq-wait",
        type=int,
        default=0,
        help="seconds to wait for the dead-letter queue",
    )
    args = parser.parse_args()

    sqs = boto3.client("sqs")
    for name in QUEUES:  # old messages would corrupt the dead-letter count
        try:
            sqs.purge_queue(QueueUrl=sqs.get_queue_url(QueueName=name)["QueueUrl"])
        except sqs.exceptions.PurgeQueueInProgress:
            pass

    buf = io.BytesIO()
    Image.new("RGB", (800, 600), "green").save(buf, "PNG")
    base, run = find_api_base(), uuid.uuid4().hex[:6]
    warm_up(base, args.users, buf.getvalue())
    started = time.time()
    with ThreadPoolExecutor(args.users) as pool:
        results = list(
            pool.map(
                lambda i: one_user(base, run, i, buf.getvalue()), range(args.users)
            )
        )

    problems = [f"{r['user']}: {p}" for r in results for p in r["problems"]]
    dlq = queue_depth(sqs, "uploads-dlq")
    deadline = time.time() + args.dlq_wait
    while dlq < args.users and time.time() < deadline:
        time.sleep(10)
        dlq = queue_depth(sqs, "uploads-dlq")
    if args.dlq_wait and dlq != args.users:
        problems.append(f"dead-letter queue holds {dlq}, expected {args.users}")

    print(
        f"{args.users} users, {time.time() - started:.1f} s, dead-letter queue: {dlq}"
    )
    print("\n".join(problems) or "all checks passed")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
