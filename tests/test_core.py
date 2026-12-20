from backend.core import Store, message


def test_confirm_idempotent():
    s = Store()
    p = s.add_patient(
        {
            "language": "en",
            "name": "Amma",
            "family_name": "Family",
            "family_email": "a@example.org",
        }
    )
    d = s.add_dose(
        p["id"], {"drug": "A", "dose": "demo", "time": "08:00", "with_food": "none"}
    )
    e = s.fire(p["id"], d["id"])
    assert s.confirm(e["id"])["status"] == "TAKEN"
    assert s.confirm(e["id"])["status"] == "TAKEN"


def test_escalation_only_pending():
    s = Store()
    p = s.add_patient(
        {
            "language": "en",
            "name": "Amma",
            "family_name": "Family",
            "family_email": "a@example.org",
        }
    )
    d = s.add_dose(
        p["id"], {"drug": "A", "dose": "demo", "time": "08:00", "with_food": "none"}
    )
    e = s.fire(p["id"], d["id"])
    s.confirm(e["id"])
    assert s.escalate(e["id"], True)["status"] == "TAKEN"


def test_repeat_then_escalate():
    s = Store()
    p = s.add_patient(
        {
            "language": "en",
            "name": "Amma",
            "family_name": "Family",
            "family_email": "a@example.org",
        }
    )
    d = s.add_dose(
        p["id"], {"drug": "A", "dose": "demo", "time": "08:00", "with_food": "none"}
    )
    e = s.fire(p["id"], d["id"])
    assert s.escalate(e["id"], True)["status"] == "REPEATED"
    assert s.escalate(e["id"])["status"] == "ESCALATED"


def test_templates():
    assert "Amma" in message("en", "tablet", "after")
    assert "अम्मा" in message("hi", "गोली", "none")
    assert "அம்மா" in message("ta", "மாத்திரை", "before")
