import json
import logging
import os
from functools import cache

from . import digest, prescription, weather
from .core import Store, now
from .storage import AWS


@cache
def service():
    return Store() if os.getenv("MOCK_AWS") == "1" else Store(AWS())


def dispatch(s, method, path, d):
    match [method, *path.strip("/").split("/")]:
        case ["POST", "patients", pid, "prescription"]:
            return 200, prescription.draft(s, pid, d)
        case ["POST", "patients", pid, "prescription", "confirm"]:
            return 201, prescription.confirm(s, pid, d)
        case ["GET", "patients", pid, "weather"]:
            p = s.patient(pid)
            return 200, {
                "city": p["city"],
                "days": p.get("weather", {}),
                "today": str(now().date()),
            }
        case ["POST", "patients", pid, "weather", "simulate"]:
            return 200, weather.refresh(
                s.db, s.patient(pid), now().date(), d.get("level") or ""
            )
        case ["GET", "patients", pid, "digest"]:
            return 200, digest.build(s, pid)
        case ["GET", "patients", pid, "digest", "latest"]:
            return 200, json.loads(s.patient(pid).get("digest", "{}"))
        case ["POST", "patients"]:
            return 201, s.add_patient(d)
        case ["POST", "patients", pid, "doses"]:
            return 201, s.add_dose(pid, d)
        case ["GET", "patients", pid, "doses"]:
            return 200, s.rows("DOSES", pid)
        case ["POST", "patients", pid, "doses", did, "fire"]:
            return 200, s.fire(pid, did)
        case ["GET", "patients", pid, "pending"]:
            return 200, s.pending(pid)
        case ["POST", "events", eid, "confirm"]:
            return 200, s.confirm(eid)
        case ["GET", "patients", pid, "dashboard"]:
            return 200, [
                e
                for e in s.rows("EVENTS", pid)
                if e["fired_at"][:10] == now().date().isoformat()
            ]
    raise KeyError


def api(event, context=None):
    if "job" in event:
        if event["job"] == "weekly":
            s = service()
            for patient in s.db.all("PATIENTS"):
                digest.build(s, patient["id"], True)
            return
        service().job(event)
        return
    try:
        d = json.loads(event.get("body") or "{}")
        if not isinstance(d, dict):
            raise TypeError("Expected a JSON object")
        code, data = dispatch(
            service(), event["requestContext"]["http"]["method"], event["rawPath"], d
        )
    except KeyError:
        code, data = 404, {"error": "Record or route not found"}
    except (ValueError, TypeError) as err:
        code, data = 400, {"error": str(err)}
    except Exception as err:  # noqa: BLE001 - sanitize service errors at HTTP boundary
        logging.getLogger(__name__).error("Service failure %s", type(err).__name__)
        code, data = (
            502,
            {"error": "Service unavailable. Check the dashboard before retrying."},
        )
    return {
        "statusCode": code,
        "headers": {"Content-Type": "application/json", "Cache-Control": "no-store"},
        "body": json.dumps(data, default=str),
    }
