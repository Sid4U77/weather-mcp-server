"""Tests for the weather MCP server tools.

The HTTP helper (server.make_nws_request) is mocked in every test,
so no test touches the network.
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import server  # noqa: E402


def run(coro):
    return asyncio.run(coro)


def mock_nws(monkeypatch, handler):
    """Replace make_nws_request with an async fake driven by `handler(url)`."""
    calls = []

    async def fake(url):
        calls.append(url)
        return handler(url)

    monkeypatch.setattr(server, "make_nws_request", fake)
    return calls


# --- get_alerts -----------------------------------------------------------


def test_get_alerts_rejects_invalid_state(monkeypatch):
    calls = mock_nws(monkeypatch, lambda url: {"features": []})
    result = run(server.get_alerts("California"))
    assert result.startswith("Error: state must be a two-letter")
    assert calls == []  # validation happens before any request


def test_get_alerts_no_active_alerts(monkeypatch):
    calls = mock_nws(monkeypatch, lambda url: {"features": []})
    result = run(server.get_alerts("ca"))  # lowercase is normalised
    assert result == "No active weather alerts for CA."
    assert calls == ["https://api.weather.gov/alerts/active/area/CA"]


def test_get_alerts_formats_alert(monkeypatch):
    payload = {
        "features": [
            {
                "properties": {
                    "event": "Heat Advisory",
                    "areaDesc": "Los Angeles County",
                    "severity": "Moderate",
                    "description": "Hot conditions expected.",
                    "instruction": "Stay hydrated.",
                }
            }
        ]
    }
    mock_nws(monkeypatch, lambda url: payload)
    result = run(server.get_alerts("CA"))
    assert "Event: Heat Advisory" in result
    assert "Area: Los Angeles County" in result
    assert "Severity: Moderate" in result
    assert "Stay hydrated." in result


def test_get_alerts_surfaces_api_error(monkeypatch):
    mock_nws(monkeypatch, lambda url: {"error": "NWS API returned HTTP 500"})
    result = run(server.get_alerts("CA"))
    assert result == "Error: NWS API returned HTTP 500"


# --- get_forecast ---------------------------------------------------------


def test_get_forecast_rejects_out_of_range_coordinates(monkeypatch):
    calls = mock_nws(monkeypatch, lambda url: {})
    result = run(server.get_forecast(123.0, -122.4194))
    assert result.startswith("Error: latitude must be between -90 and 90")
    assert calls == []


def test_get_forecast_returns_periods(monkeypatch):
    def handler(url):
        if "/points/" in url:
            return {"properties": {"forecast": "https://api.weather.gov/gridpoints/MTR/85,105/forecast"}}
        return {
            "properties": {
                "periods": [
                    {
                        "name": "Tonight",
                        "temperature": 52,
                        "temperatureUnit": "F",
                        "windSpeed": "5 mph",
                        "windDirection": "W",
                        "detailedForecast": "Clear skies.",
                    }
                ]
            }
        }

    calls = mock_nws(monkeypatch, handler)
    result = run(server.get_forecast(37.7749, -122.4194))
    assert "Tonight:" in result
    assert "Temperature: 52°F" in result
    assert "Clear skies." in result
    assert calls[0] == "https://api.weather.gov/points/37.7749,-122.4194"
    assert len(calls) == 2


def test_get_forecast_surfaces_points_error(monkeypatch):
    mock_nws(monkeypatch, lambda url: {"error": "outside the US"})
    result = run(server.get_forecast(49.28, -123.12))
    assert result == "Error: outside the US"


# --- tool annotations -----------------------------------------------------


def test_both_tools_carry_read_only_annotations():
    tools = {tool.name: tool for tool in run(server.mcp.list_tools())}
    assert set(tools) == {"get_alerts", "get_forecast"}
    for tool in tools.values():
        ann = tool.annotations
        assert ann is not None
        assert ann.readOnlyHint is True
        assert ann.destructiveHint is False
        assert ann.idempotentHint is True
        assert ann.openWorldHint is True
