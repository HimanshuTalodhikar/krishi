"""Module 8: live data tools. Prices and weather are fetched live, cached briefly, always time-stamped,
and never written into the vector index. The LLM only phrases the structured result."""
import json
import time
from datetime import datetime

import httpx

from .config import CACHE_DIR, DATAGOV_KEY, MANDI_RESOURCE

UA = {"User-Agent": "agri-voice-assistant/1.0 (student prototype)"}
_RATE = {"last": 0.0}


def _cached(key: str, ttl: int, fn):
    p = CACHE_DIR / (key.replace("/", "_")[:150] + ".json")
    if p.exists() and time.time() - p.stat().st_mtime < ttl:
        return json.loads(p.read_text())
    wait = 0.5 - (time.time() - _RATE["last"])       # simple client-side rate limit (2 req/s)
    if wait > 0: time.sleep(wait)
    _RATE["last"] = time.time()
    val = fn()
    p.write_text(json.dumps(val, ensure_ascii=False))
    return val


def mandi_prices(commodity: str, state: str | None = None, district: str | None = None,
                 market: str | None = None, limit: int = 500) -> dict:
    """Agmarknet daily prices via data.gov.in (Rs/quintal). Fetches the commodity for the state, then matches the
    requested market/district by partial name (Agmarknet names look like 'Indore APMC', 'Lasalgaon')."""
    def fetch():
        params = {"api-key": DATAGOV_KEY, "format": "json", "limit": limit, "filters[commodity]": commodity.title()}
        if state: params["filters[state.keyword]"] = state.title()
        r = httpx.get(f"https://api.data.gov.in/resource/{MANDI_RESOURCE}", params=params, headers=UA, timeout=25)
        r.raise_for_status()
        return r.json().get("records", [])
    recs = _cached(f"mandi_{commodity}_{state}".lower(), 3600, fetch)
    rows = [{"market": r["market"].strip(), "district": r["district"], "state": r["state"], "variety": r.get("variety"),
             "min": float(r["min_price"]), "max": float(r["max_price"]), "modal": float(r["modal_price"]),
             "date": r["arrival_date"]} for r in recs]
    matched_on = "state"
    for key, val in (("market", market), ("district", district), ("market", district), ("district", market)):
        if val:
            sel = [r for r in rows if val.lower()[:5] in r[key].lower()]
            if sel:
                rows, matched_on = sel, key; break
    rows.sort(key=lambda r: datetime.strptime(r["date"], "%d/%m/%Y"), reverse=True)
    return {"source": "Agmarknet via data.gov.in (Ministry of Agriculture & Farmers Welfare)",
            "unit": "Rs per quintal", "commodity": commodity, "state": state, "requested_market": market or district,
            "matched_on": matched_on, "records": rows[:8],
            "data_as_of": rows[0]["date"] if rows else None, "fetched_at": datetime.now().strftime("%d %b %Y %H:%M")}


def geocode(place: str) -> dict | None:
    def fetch():
        r = httpx.get("https://geocoding-api.open-meteo.com/v1/search",
                      params={"name": place, "count": 5, "countryCode": "IN"}, headers=UA, timeout=15)
        r.raise_for_status(); return r.json().get("results", [])
    res = _cached(f"geo_{place}".lower(), 86400 * 30, fetch)
    return res[0] if res else None


def weather(place: str) -> dict:
    """7-day forecast + farming flags (spray window, heavy rain) from Open-Meteo (ECMWF/GFS/IMD-blended models)."""
    g = geocode(place)
    if not g:
        return {"error": f"location '{place}' not found"}
    def fetch():
        r = httpx.get("https://api.open-meteo.com/v1/forecast", headers=UA, timeout=20, params={
            "latitude": g["latitude"], "longitude": g["longitude"], "timezone": "Asia/Kolkata", "forecast_days": 7,
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,"
                     "wind_speed_10m_max"})
        r.raise_for_status(); return r.json()
    d = _cached(f"wx_{g['latitude']:.2f}_{g['longitude']:.2f}", 3 * 3600, fetch)["daily"]
    days = [{"date": d["time"][i], "tmax": d["temperature_2m_max"][i], "tmin": d["temperature_2m_min"][i],
             "rain_mm": d["precipitation_sum"][i], "rain_prob": d["precipitation_probability_max"][i],
             "wind_kmh": d["wind_speed_10m_max"][i]} for i in range(len(d["time"]))]
    for x in days:
        x["ok_to_spray"] = (x["rain_prob"] or 0) < 40 and (x["wind_kmh"] or 0) < 15
    return {"source": "Open-Meteo forecast (open data, CC BY 4.0)", "place": f"{g['name']}, {g.get('admin1', '')}",
            "days": days, "data_as_of": datetime.now().strftime("%d %b %Y %H:%M"),
            "note": "For official agromet advisories see IMD / Meghdoot."}
