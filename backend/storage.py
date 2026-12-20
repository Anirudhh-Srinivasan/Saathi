import json
import logging
import os
import threading
from datetime import datetime
from functools import cache


@cache
def client(name):
    import boto3
    from botocore.config import Config

    return boto3.client(
        name,
        region_name=os.getenv("BEDROCK_REGION") if name == "bedrock-runtime" else None,
        config=Config(connect_timeout=3, read_timeout=18, retries={"max_attempts": 0}),
    )


class Memory:
    mock = True

    def __init__(self):
        self.rows = {}
        self.lock = threading.Lock()

    def get(self, table, key):
        with self.lock:
            return self.rows[table, key].copy()

    def all(self, table):
        with self.lock:
            return [v.copy() for (t, k), v in self.rows.items() if t == table]

    def put(self, table, row):
        with self.lock:
            self.rows[table, row["id"]] = row.copy()

    def update(self, table, key, changes, expected=None):
        with self.lock:
            row = self.rows[table, key]
            if expected and row["status"] not in expected:
                return False
            row.update(changes)
            return True

    def schedule(self, when, payload, callback):
        timer = threading.Timer(
            max(0, (when - datetime.now(when.tzinfo)).total_seconds()),
            callback,
            [payload],
        )
        timer.daemon = True
        timer.start()

    def publish(self, text):
        print("SNS:", text, flush=True)

    def audio(self, *args):
        return None

    def url(self, key):
        return None


class AWS:
    mock = False

    def __init__(self):
        import boto3

        db = boto3.resource("dynamodb")
        self.tables = {
            k: db.Table(os.environ[k + "_TABLE"])
            for k in ("PATIENTS", "DOSES", "EVENTS")
        }

    def get(self, table, key):
        return self.tables[table].get_item(Key={"id": key}, ConsistentRead=True)["Item"]

    def all(self, table):
        args = {"ConsistentRead": True}
        while True:
            page = self.tables[table].scan(**args)
            yield from page["Items"]
            if "LastEvaluatedKey" not in page:
                break
            args["ExclusiveStartKey"] = page["LastEvaluatedKey"]

    def put(self, table, row):
        self.tables[table].put_item(Item=row)

    def update(self, table, key, changes, expected=None):
        names = {"#" + k: k for k in changes}
        values = {":" + k: v for k, v in changes.items()}
        condition = "attribute_exists(id)"
        if expected:
            vals = {f":old{i}": v for i, v in enumerate(expected)}
            values.update(vals)
            condition += " AND #status IN (" + ",".join(vals) + ")"
        t = self.tables[table]
        try:
            t.update_item(
                Key={"id": key},
                UpdateExpression="SET " + ",".join(f"#{k}=:{k}" for k in changes),
                ConditionExpression=condition,
                ExpressionAttributeNames=names,
                ExpressionAttributeValues=values,
            )
            return True
        except t.meta.client.exceptions.ConditionalCheckFailedException:
            return False

    def schedule(self, when, payload, callback):
        scheduler = client("scheduler")
        try:
            scheduler.create_schedule(
                Name="saathi-" + payload["job"] + "-" + payload["id"],
                ScheduleExpression=when.strftime("at(%Y-%m-%dT%H:%M:%S)"),
                ScheduleExpressionTimezone="Asia/Kolkata",
                FlexibleTimeWindow={"Mode": "OFF"},
                ActionAfterCompletion="DELETE",
                Target={
                    "Arn": os.environ["TARGET_ARN"],
                    "RoleArn": os.environ["SCHEDULER_ROLE"],
                    "Input": json.dumps(payload),
                },
            )
        except scheduler.exceptions.ConflictException:
            pass

    def publish(self, text):
        client("sns").publish(TopicArn=os.environ["SNS_TOPIC_ARN"], Message=text)

    def audio(self, key, text, lang, voice):
        if voice:
            try:
                stream = client("polly").synthesize_speech(
                    Text=text, LanguageCode=lang, VoiceId=voice, OutputFormat="mp3"
                )["AudioStream"]
                client("s3").put_object(
                    Bucket=os.environ["BUCKET"],
                    Key=key,
                    Body=stream.read(),
                    ContentType="audio/mpeg",
                )
                return key
            except Exception:  # noqa: BLE001 - optional external service fallback
                logging.getLogger(__name__).warning("Using browser speech")

    def url(self, key):
        if key:
            return client("s3").generate_presigned_url(
                "get_object",
                Params={"Bucket": os.environ["BUCKET"], "Key": key},
                ExpiresIn=900,
            )
