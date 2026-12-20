import json, logging
from urllib.parse import urlencode
from urllib.request import urlopen
from datetime import timedelta

COLD_C = 12
SEVERE_C = 5
FOG_METRES = 1000
LINES = {
    "en": " If you're going out, dress warmly and watch for poor visibility.",
    "hi": " बाहर जाते समय गर्म कपड़े पहनें और धुंध का ध्यान रखें।",
    "ta": " வெளியே செல்லும்போது சூடான ஆடை அணிந்து பனிமூட்டத்தில் கவனமாக இருங்கள்.",
}


def location(data):
    city = data.get("city", "Chennai")
    if not isinstance(city, str) or not city.strip():
        raise ValueError("Check city")
    if city.strip().lower() != "chennai" and (
        not str(data.get("lat", "")) or not str(data.get("lon", ""))
    ):
        raise ValueError("Enter coordinates for your city")
    lat = float(data.get("lat", 13.0827))
    lon = float(data.get("lon", 80.2707))
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Invalid coordinates")
    return dict(city=city.strip(), lat=str(lat), lon=str(lon))


def risk(temp, visibility=None):
    return {
        "level": "SEVERE_COLD"
        if temp <= SEVERE_C
        else "COLD"
        if temp <= COLD_C
        else "NORMAL",
        "fog": visibility is not None and visibility < FOG_METRES,
        "simulated": False,
    }


def forecast(p, mock):
    if mock:
        return risk(25)
    query = urlencode(
        dict(
            latitude=p["lat"],
            longitude=p["lon"],
            daily="temperature_2m_min",
            hourly="visibility",
            forecast_days=1,
            timezone="Asia/Kolkata",
        )
    )
    with urlopen(
        "https://api.open-meteo.com/v1/forecast?" + query, timeout=4
    ) as response:
        data = json.load(response)
    temp = data["daily"]["temperature_2m_min"][0]
    visibility = min(
        (v for v in data.get("hourly", {}).get("visibility", []) if v is not None),
        default=None,
    )
    return dict(risk(temp, visibility), min_c=str(temp))


def refresh(db, p, date, level=None):
    day = str(date)
    days = {
        k: v
        for k, v in p.get("weather", {}).items()
        if k >= str(date - timedelta(days=6))
    }
    if level is not None:
        if level not in ("NORMAL", "COLD", "SEVERE_COLD", "FOG"):
            raise ValueError("Invalid weather level")
        days[day] = dict(
            level="NORMAL" if level == "FOG" else level,
            fog=level == "FOG",
            simulated=True,
        )
    elif not days.get(day, {}).get("simulated"):
        try:
            days[day] = forecast(p, db.mock)
        except Exception:
            logging.warning("Forecast unavailable")
            days.setdefault(day, dict(level="UNKNOWN", fog=False, simulated=False))
    db.update("PATIENTS", p["id"], {"weather": days})
    return days


def line(p, date):
    w = p.get("weather", {}).get(str(date), {})
    return (
        LINES[p["language"]]
        if w.get("level") in ("COLD", "SEVERE_COLD") or w.get("fog")
        else ""
    )
