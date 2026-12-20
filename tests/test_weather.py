from backend.core import Store, now
from backend.handlers import dispatch
from backend.weather import line, risk


def test_thresholds():
    assert [risk(t)["level"] for t in (5, 5.1, 12, 12.1)] == [
        "SEVERE_COLD",
        "COLD",
        "COLD",
        "NORMAL",
    ]
    assert risk(22, 999)["fog"] and not risk(22, 1000)["fog"] and not risk(22)["fog"]


def test_simulation():
    s = Store()
    pid = s.add_patient(
        {"name": "A", "family_name": "B", "family_email": "b@example.org"}
    )["id"]
    assert not line(s.patient(pid), now().date())
    dispatch(s, "POST", f"/patients/{pid}/weather/simulate", {"level": "SEVERE_COLD"})
    s.job({"job": "weather"})
    for lang in ("en", "ta", "hi"):
        assert line(dict(s.patient(pid), language=lang), now().date())
