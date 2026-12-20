"""Print how many files each user has in each status.

Usage: uv run python -m src.history [--prefix sim-]
"""

import argparse
from collections import Counter

import boto3


def counts(prefix=""):
    """Return {(user_id, status): n} for users whose id starts with prefix."""
    # shortcut: full table Scan; at scale use a GSI or Athena.
    table = boto3.resource("dynamodb").Table("files")
    found, kwargs = Counter(), {}
    while True:
        page = table.scan(
            ProjectionExpression="user_id, #s",
            ExpressionAttributeNames={"#s": "status"},
            **kwargs,
        )
        for item in page["Items"]:
            if item["user_id"].startswith(prefix):
                found[(item["user_id"], item["status"])] += 1
        if "LastEvaluatedKey" not in page:
            return dict(found)
        kwargs = {"ExclusiveStartKey": page["LastEvaluatedKey"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prefix", default="")
    found = counts(parser.parse_args().prefix)
    totals = Counter()
    for (user, status), n in sorted(found.items()):
        print(f"{user:30} {status:8} {n}")
        totals[status] += n
    print("total:", dict(totals))


if __name__ == "__main__":
    main()
