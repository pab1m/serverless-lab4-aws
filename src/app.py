# src/app.py
import json
import boto3
import os
from datetime import datetime, timezone

TABLE_NAME = os.environ.get("TABLE_NAME")
QUEUE_URL  = os.environ.get("QUEUE_URL")

dynamodb   = boto3.resource("dynamodb")
table      = dynamodb.Table(TABLE_NAME)
sqs        = boto3.client("sqs")
comprehend = boto3.client("comprehend", region_name="eu-central-1")


def handler(event, context):
    try:
        request_context = event.get("requestContext", {})
        http            = request_context.get("http", {})
        http_method     = http.get("method", "")
        path            = http.get("path", "")

        if http_method == "POST" and path == "/events":
            return handle_post_event(event)

        if http_method == "GET" and "/entities" in path:
            event_id = path.split("/")[2]
            return handle_get_entities(event_id)

        return _response(405, {"message": "Method Not Allowed"})

    except Exception as e:
        print(f"[ERROR] {str(e)}")
        return _response(500, {"message": "Internal Server Error"})


def handle_post_event(event):
    raw_body = event.get("body") or "{}"
    body     = json.loads(raw_body)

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


def handle_get_entities(event_id):
    result = table.get_item(Key={"idempotency_key": event_id})

    if "Item" not in result:
        return _response(404, {"message": f"Event '{event_id}' not found"})

    item       = result["Item"]
    event_data = json.loads(item.get("event_data", "{}"))

    text_to_analyze = _build_text_from_event(event_data)

    if not text_to_analyze.strip():
        return _response(400, {"message": "No text content found in event data"})

    try:
        comprehend_response = comprehend.detect_entities(
            Text=text_to_analyze,
            LanguageCode="en"
        )
    except Exception as e:
        print(f"[WARN] Comprehend error: {str(e)}")
        return _response(503, {"message": "AI service temporarily unavailable"})

    entities = [
        {
            "text":       ent["Text"],
            "type":       ent["Type"],
            "confidence": round(ent["Score"], 4)
        }
        for ent in comprehend_response.get("Entities", [])
        if ent["Score"] >= 0.80
    ]

    table.update_item(
        Key={"idempotency_key": event_id},
        UpdateExpression="SET entities = :e, analyzed_at = :t",
        ExpressionAttributeValues={
            ":e": json.dumps(entities),
            ":t": datetime.now(timezone.utc).isoformat()
        }
    )

    print(f"[INFO] Extracted {len(entities)} entities for event: {event_id}")
    return _response(200, {
        "idempotency_key": event_id,
        "analyzed_text":   text_to_analyze,
        "entities":        entities,
        "total":           len(entities)
    })


def _build_text_from_event(event_data: dict) -> str:
    parts = []
    for value in event_data.values():
        if isinstance(value, str):
            parts.append(value)
        elif isinstance(value, (int, float)):
            parts.append(str(value))
    return " ".join(parts)


def _response(status_code: int, body: dict) -> dict:
    return {
        "statusCode": status_code,
        "headers":    {"Content-Type": "application/json"},
        "body":       json.dumps(body, ensure_ascii=False)
    }