import json

import pytest

from backend.core import Store
from backend.handlers import dispatch
from backend.prescription import parse

row = {
    "drug": "Demo",
    "dose": "one",
    "times": ["09:00"],
    "with_food": "none",
    "confidence": 0.7,
    "source_line": "Demo one 09:00",
}


def test_fences():
    assert parse("```json\n" + json.dumps([row]) + "\n```") == [row]


@pytest.mark.parametrize(
    "bad",
    [
        "oops",
        "{}",
        "[]",
        *[
            json.dumps([dict(row, **x)])
            for x in (
                {"times": ["24:00"]},
                {"confidence": True},
                {"confidence": 2},
                {"with_food": "maybe"},
                {"dose": 2},
            )
        ],
    ],
)
def test_bad(bad):
    with pytest.raises(ValueError):
        parse(bad)


def test_review():
    s = Store()
    pid = s.add_patient(
        {"name": "A", "family_name": "B", "family_email": "b@example.org"}
    )["id"]
    path = f"/patients/{pid}/prescription"
    code, data = dispatch(s, "POST", path, {"image": "/9j/"})
    items = data["draft"]
    assert code == 200 and items[-1]["confidence"] < 0.5
    with pytest.raises(ValueError):
        dispatch(s, "POST", path + "/confirm", {"items": items})
    assert not s.rows("DOSES", pid)
    items[-1]["dose"] = "edited"
    code, saved = dispatch(s, "POST", path + "/confirm", {"items": items})
    assert code == 201 and len(saved) == 4 and saved[-1]["dose"] == "edited"


def test_aws_flow_with_stubbed_clients(monkeypatch):
    from unittest.mock import Mock

    from backend import prescription

    s = Store()
    pid = s.add_patient(
        {"name": "A", "family_name": "B", "family_email": "demo@example.com"}
    )["id"]
    s.db.mock = False
    services = {key: Mock() for key in ("s3", "textract", "bedrock-runtime")}
    monkeypatch.setattr(prescription, "client", services.__getitem__)
    monkeypatch.setenv("BUCKET", "demo")
    monkeypatch.setenv("BEDROCK_MODEL_ID", "test-model")
    services["textract"].detect_document_text.return_value = {
        "Blocks": [{"BlockType": "LINE", "Text": row["source_line"]}]
    }
    converse = services["bedrock-runtime"].converse
    converse.return_value = {
        "output": {"message": {"content": [{"text": json.dumps([row])}]}}
    }
    result = prescription.draft(s, pid, {"image": "/9j/"})
    key = services["s3"].put_object.call_args.kwargs["Key"]
    assert key.startswith("prescriptions/")
    services["textract"].detect_document_text.assert_called_once_with(
        Document={"S3Object": {"Bucket": "demo", "Name": key}}
    )
    assert converse.call_args.kwargs["modelId"] == "test-model"
    assert result["draft"] == [row] and not s.rows("DOSES", pid)
