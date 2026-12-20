from datetime import date

from backend.digest import calculate, summary

end = date(2026, 1, 7)


def event(status, time="08:00", day="2026-01-01"):
    return {"status": status, "time": time, "fired_at": day + "T08:00:00+05:30"}


def test_empty():
    d = calculate([], end)
    assert (
        d["total"] == d["taken"] == d["adherence"] == d["escalations"] == 0
        and not d["most_missed"]
    )


def test_counts():
    d = calculate(
        [
            event("TAKEN"),
            event("PENDING"),
            event("REPEATED"),
            event("ESCALATED"),
            event("ESCALATED"),
            event("ESCALATED", "21:00"),
            event("TAKEN", day="2025-12-31"),
        ],
        end,
    )
    assert (
        d["taken"],
        d["total"],
        d["adherence"],
        d["escalations"],
        d["most_missed"],
    ) == (1, 6, 16.7, 3, ["morning"])
    assert summary(d, True)[1] == "template"


def test_failure(monkeypatch):
    def fail(*args):
        raise RuntimeError()

    monkeypatch.setattr("backend.digest.converse", fail)
    assert summary(calculate([], end), False)[1] == "template"


def test_weekly_job(monkeypatch, capsys):
    from backend import handlers
    from backend.core import Store

    s = Store()
    monkeypatch.setattr(handlers, "service", lambda: s)
    for name in ("One", "Two"):
        s.add_patient(
            {"name": name, "family_name": "Test", "family_email": "test@example.com"}
        )
    handlers.api({"job": "weekly"})
    assert capsys.readouterr().out.count("SNS: Weekly reminders") == 2
    assert all("digest" in p for p in s.db.all("PATIENTS"))
