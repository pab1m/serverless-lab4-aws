import json
import boto3
import os
from datetime import datetime, timezone

TABLE_NAME  = os.environ.get("TABLE_NAME")
QUEUE_URL   = os.environ.get("QUEUE_URL")

dynamodb = boto3.resource("dynamodb")
table    = dynamodb.Table(TABLE_NAME)
sqs      = boto3.client("sqs")


def handler(event, context):
    try:
        http_method = event.get("requestContext", {}).get("http", {}).get("method", "")

        if not http_method:
            http_method = event.get("requestContext", {}).get("httpMethod", "")

        if http_method != "POST":
            return _response(405, {"message": "Method Not Allowed"})

        raw_body = event.get("body") or "{}"
        body = json.loads(raw_body)

        idempotency_key = body.get("idempotency_key")
        if not idempotency_key:
            return _response(400, {"message": "idempotency_key is required"})

        event_data = body.get("data", {})

        existing = table.get_item(Key={"idempotency_key": idempotency_key})
        if "Item" in existing:
            return _response(200, {
                "status":          "duplicate",
                "idempotency_key": idempotency_key,
                "message":         "Event with this key already processed"
            })

        now = datetime.now(timezone.utc).isoformat()
        table.put_item(Item={
            "idempotency_key": idempotency_key,
            "event_data":      json.dumps(event_data),
            "created_at":      now,
            "status":          "queued"
        })

        sqs.send_message(
            QueueUrl=QUEUE_URL,
            MessageBody=json.dumps({
                "idempotency_key": idempotency_key,
                "event_data":      event_data,
                "created_at":      now
            }),
            MessageGroupId="events"
        )

        print(f"[INFO] Queued event: {idempotency_key}")
        return _response(201, {
            "status":          "queued",
            "idempotency_key": idempotency_key
        })

    except Exception as e:
        print(f"[ERROR] {str(e)}")
        return _response(500, {"message": "Internal Server Error"})


def _response(status_code: int, body: dict) -> dict:
    return {
        "statusCode": status_code,
        "headers":    {"Content-Type": "application/json"},
        "body":       json.dumps(body)
    }