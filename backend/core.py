import os
import re
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from . import weather
from .storage import Memory

IST = ZoneInfo("Asia/Kolkata")
# TODO verify available voices in the deployment region.
LANGS = {"en": ("en-US", "Joanna"), "hi": ("hi-IN", "Aditi"), "ta": ("ta-IN", None)}
CLOCK = r"(?:[01][0-9]|2[0-3]):[0-5][0-9]"


def now():
    return datetime.now(IST)


def uid():
    return str(uuid.uuid4())


def required(d, k):
    v = d.get(k)
    if not isinstance(v, str) or not v.strip() or len(v) > 200:
        raise ValueError("Check " + k)
    return v.strip()


def message(language, drug, with_food, name=None, dose=""):
    name = name or {"en": "Amma", "hi": "अम्मा", "ta": "அம்மா"}[language]
    label = f"{drug} {dose}".strip()
    before, after = {
        "hi": ("खाने से पहले", "खाने के बाद"),
        "ta": ("உணவுக்கு முன்", "உணவுக்குப் பின்"),
        "en": ("before food", "after food"),
    }[language]
    note = {"before": before, "after": after, "none": ""}[with_food]
    label = (label + " " + note).strip()
    if language == "hi":
        return f"{name}, याद दिलाने का समय है। {label}। लेने के बाद Taken दबाएँ।"
    if language == "ta":
        return f"{name}, நினைவூட்டல். {label}. எடுத்த பிறகு Taken பொத்தானை அழுத்தவும்."
    return f"{name}, it's time for your {label}. Once taken, tap Taken."


class Store:
    def __init__(self, db=None):
        self.db = db or Memory()

    def add_patient(self, d):
        p = {
            "id": uid(),
            "name": required(d, "name"),
            "language": d.get("language", "en"),
            **weather.location(d),
            "family_name": required(d, "family_name"),
            "family_email": required(d, "family_email"),
        }
        if p["language"] not in LANGS:
            raise ValueError("Check language")
        self.db.put("PATIENTS", p)
        weather.refresh(self.db, p, now().date())
        return p

    def patient(self, pid):
        return self.db.get("PATIENTS", pid)

    def rows(self, table, pid):
        self.patient(pid)
        return sorted(
            [r for r in self.db.all(table) if r["patient_id"] == pid],
            key=lambda r: r.get("fired_at", r["time"]),
        )

    def add_dose(self, pid, d):
        self.patient(pid)
        row = {
            "id": uid(),
            "patient_id": pid,
            **{k: required(d, k) for k in ("drug", "dose", "time", "with_food")},
        }
        if not re.fullmatch(CLOCK, row["time"]) or row["with_food"] not in (
            "before",
            "after",
            "none",
        ):
            raise ValueError("Check time and food")
        self.db.put("DOSES", row)
        self.next_fire(row)
        return row

    def next_fire(self, d):
        t = now()
        h, m = map(int, d["time"].split(":"))
        due = t.replace(hour=h, minute=m, second=0, microsecond=0)
        if due <= t:
            due += timedelta(days=1)
        self.db.schedule(
            due,
            {
                "job": "fire",
                "id": d["id"] + "-" + due.date().isoformat(),
                "dose": d["id"],
            },
            self.job,
        )

    def job(self, data):
        if data["job"] == "weather":
            for patient in self.db.all("PATIENTS"):
                weather.refresh(self.db, patient, now().date())
            return
        if data["job"] == "fire":
            d = self.db.get("DOSES", data["dose"])
            self.next_fire(d)
            return self.fire(d["patient_id"], d["id"])
        return self.escalate(data["id"], data["job"] == "repeat")

    def check(self, eid, job, env):
        self.db.schedule(
            now() + timedelta(minutes=float(os.getenv(env, "1"))),
            {"job": job, "id": eid},
            self.job,
        )

    def render(self, e):
        return dict(e, audio_url=self.db.url(e["audio_key"]))

    def fire(self, pid, did):
        p = self.patient(pid)
        d = self.db.get("DOSES", did)
        if d["patient_id"] != pid:
            raise KeyError
        eid = uid()
        lang, voice = LANGS[p["language"]]
        text = message(p["language"], d["drug"], d["with_food"], p["name"], d["dose"])
        text += weather.line(p, now().date())
        key = self.db.audio("audio/" + eid + ".mp3", text, lang, voice)
        ev = dict(
            d,
            id=eid,
            dose_id=did,
            status="PENDING",
            fired_at=now().isoformat(),
            text=text,
            audio_key=key,
            use_browser_tts=not key,
            lang_code=lang,
        )
        self.db.put("EVENTS", ev)
        self.check(eid, "repeat", "ESCALATION_MINUTES")
        return self.render(ev)

    def pending(self, pid):
        return next(
            (
                self.render(e)
                for e in self.rows("EVENTS", pid)
                if e["status"] in ("PENDING", "REPEATED")
            ),
            {},
        )

    def confirm(self, eid):
        self.db.update(
            "EVENTS",
            eid,
            {"status": "TAKEN", "confirmed_at": now().isoformat()},
            ["PENDING", "REPEATED"],
        )
        return self.db.get("EVENTS", eid)

    def escalate(self, eid, repeat=False):
        e = self.db.get("EVENTS", eid)
        if repeat:
            if self.db.update("EVENTS", eid, {"status": "REPEATED"}, ["PENDING"]):
                self.check(eid, "alert", "REPEAT_MINUTES")
        elif self.db.update("EVENTS", eid, {"status": "ESCALATED"}, ["REPEATED"]):
            name = self.patient(e["patient_id"])["name"]
            self.db.publish(f"{name} hasn't confirmed the {e['time']} reminder.")
        return self.db.get("EVENTS", eid)
