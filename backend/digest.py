import json
import logging
import re
from collections import Counter
from datetime import datetime, timedelta

from .core import IST, now
from .prescription import converse

PROMPT = """Write a friendly 3–4 sentence English weekly reminder summary using only the supplied numbers and time period. No medical advice, diagnosis, recommendations or speculation. Say 'taken' only for confirmed events. Outstanding reminders are not misses. Use digits for numbers, include the taken count and total, mention escalations and the most missed period if present. Plain text only."""


def calculate(events, end):
    start = end - timedelta(days=6)
    week = [
        e
        for e in events
        if start <= datetime.fromisoformat(e["fired_at"]).astimezone(IST).date() <= end
    ]
    total = len(week)
    taken = sum(e["status"] == "TAKEN" for e in week)
    misses = Counter()
    for e in week:
        if e["status"] == "ESCALATED":
            hour = int(e["time"][:2])
            misses[
                "morning"
                if 5 <= hour < 12
                else "afternoon"
                if 12 <= hour < 17
                else "evening"
                if 17 <= hour < 21
                else "night"
            ] += 1
    return {
        "start": str(start),
        "end": str(end),
        "taken": taken,
        "total": total,
        "adherence": round(100 * taken / total, 1) if total else 0,
        "escalations": sum(misses.values()),
        "most_missed": sorted(
            k for k, v in misses.items() if v == max(misses.values())
        ),
    }


def summary(stats, mock):
    periods = " and ".join(stats["most_missed"])
    text = f"{stats['taken']} of {stats['total']} reminders marked taken ({stats['adherence']}%). Escalations: {stats['escalations']}. "
    text += (
        f"Most missed: {periods}." if periods else "No missed confirmations recorded."
    )
    if not mock:
        try:
            facts = {k: v for k, v in stats.items() if k not in ("start", "end")}
            result = converse(PROMPT, json.dumps(facts)).strip()
            allowed = {float(v) for v in facts.values() if isinstance(v, (int, float))}
            numbers = {float(v) for v in re.findall(r"\d+(?:\.\d+)?", result)}
            if (
                len(result) <= 500
                and 3 <= len(re.split(r"(?<=[.!?])\s+", result)) <= 4
                and {stats["taken"], stats["total"]} <= numbers <= allowed
            ):
                return result, "bedrock"
        except Exception:  # noqa: BLE001 - optional external service fallback
            logging.getLogger(__name__).warning("Digest using template")
    return text, "template"


def build(s, pid, publish=False):
    p = s.patient(pid)
    stats = calculate(s.rows("EVENTS", pid), now().date())
    text, source = summary(stats, s.db.mock)
    report = dict(stats, summary=text, source=source, generated_at=now().isoformat())
    s.db.update("PATIENTS", pid, {"digest": json.dumps(report)})
    if publish:
        s.db.publish(
            f"Weekly reminders for {p['name']} • {stats['start']} to {stats['end']}\n{text}"
        )
    return report
