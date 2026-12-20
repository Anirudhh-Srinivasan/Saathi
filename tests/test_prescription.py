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
