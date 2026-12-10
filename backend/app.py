"""Weather MCP server — FastAPI HTTP wrapper.

Exposes the exact same live tools from ``../server.py``
(``get_alerts`` / ``get_forecast`` against api.weather.gov) over plain
HTTP, so any HTTP client can use them without speaking MCP. No logic
is re-implemented here: the endpoints await the MCP tool functions
directly.
"""

import sys
from pathlib import Path

from fastapi import FastAPI, Query
from pydantic import BaseModel

HERE = Path(__file__).parent
PROJECT_DIR = HERE.parent
sys.path.insert(0, str(PROJECT_DIR))

from server import get_alerts, get_forecast  # noqa: E402

app = FastAPI(
    title="Weather MCP — HTTP wrapper",
    description="Live National Weather Service data via HTTP.",
)


class AlertsResponse(BaseModel):
    state: str
    alerts: str


class ForecastResponse(BaseModel):
    latitude: float
    longitude: float
    forecast: str


@app.get("/health")
def health():
    return {"status": "ok", "source": "api.weather.gov (live, no key)"}


@app.get("/alerts", response_model=AlertsResponse)
async def alerts(state: str = Query(..., description="Two-letter US state code, e.g. CA")):
    text = await get_alerts(state)
    return AlertsResponse(state=state.strip().upper(), alerts=text)


@app.get("/forecast", response_model=ForecastResponse)
async def forecast(
    lat: float = Query(..., description="Latitude, e.g. 37.7749"),
    lon: float = Query(..., description="Longitude, e.g. -122.4194"),
):
    text = await get_forecast(lat, lon)
    return ForecastResponse(latitude=lat, longitude=lon, forecast=text)
