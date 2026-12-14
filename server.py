"""Weather MCP server — exposes the US National Weather Service as MCP tools.

Tools:
  - get_alerts(state): active weather alerts for a US state (e.g. "CA").
  - get_forecast(latitude, longitude): 7-day forecast for a lat/lon point.

Transport: stdio (the standard MCP transport for local servers).
No API key is needed: api.weather.gov is free and public.
Network failures are reported as clear error text — weather is never faked.
"""

import os
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

# Create an MCP server
mcp = FastMCP("weather")

# Both tools only read live data from api.weather.gov: they change
# nothing, are safe to repeat, and reach an external (open-world) API.
READ_ONLY_ANNOTATIONS = ToolAnnotations(
    readOnlyHint=True,
    destructiveHint=False,
    idempotentHint=True,
    openWorldHint=True,
)

# Constants
NWS_API_BASE = "https://api.weather.gov"
USER_AGENT = "weather-mcp-server/1.0"


def _proxy_url() -> str | None:
    """Proxy from the environment, if one is set.

    Read explicitly (instead of httpx's trust_env) because httpx 0.29
    fails to parse IPv6 entries (e.g. "[::1]") in this sandbox's NO_PROXY
    list, and because a direct connection is blocked here. With no proxy
    env var set this returns None and httpx connects directly.
    """
    return (
        os.environ.get("HTTPS_PROXY")
        or os.environ.get("https_proxy")
        or os.environ.get("HTTP_PROXY")
        or os.environ.get("http_proxy")
    )


def _verify_arg() -> str | bool:
    """TLS trust store for httpx.

    httpx/certifi ignores the SSL_CERT_FILE env var, but this sandbox's
    egress proxy terminates TLS with a custom CA published via
    SSL_CERT_FILE (also /etc/ssl/certs/ca-certificates.crt). Use that
    bundle when present; otherwise fall back to httpx's default (certifi).
    """
    bundle = os.environ.get("SSL_CERT_FILE")
    if bundle and os.path.exists(bundle):
        return bundle
    return True


async def make_nws_request(url: str) -> dict[str, Any] | None:
    """Make a request to the NWS API with a proper User-Agent (required)."""
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/geo+json",
    }
    try:
        async with httpx.AsyncClient(
            proxy=_proxy_url(),
            trust_env=False,
            verify=_verify_arg(),
            timeout=30.0,
        ) as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            return response.json()
    except httpx.HTTPStatusError as exc:
        # e.g. 404 for a point outside the US, 500s from the service
        return {
            "error": f"NWS API returned HTTP {exc.response.status_code} "
            f"for {url}. The service may be down or the location may be "
            f"outside the US."
        }
    except httpx.RequestError as exc:
        # Network down, DNS failure, timeout, etc. — say so plainly.
        return {
            "error": f"Could not reach the National Weather Service API "
            f"({exc}). Check your internet connection and try again. "
            f"No weather data was returned."
        }


def format_alert(feature: dict) -> str:
    """Format a single NWS alert feature as readable text."""
    props = feature["properties"]
    return f"""
Event: {props.get('event', 'Unknown')}
Area: {props.get('areaDesc', 'Unknown')}
Severity: {props.get('severity', 'Unknown')}
Description: {props.get('description', 'No description available')}
Instructions: {props.get('instruction', 'No specific instructions provided')}
"""


@mcp.tool(annotations=READ_ONLY_ANNOTATIONS)
async def get_alerts(state: str) -> str:
    """Get weather alerts for a US state.

    Args:
        state: Two-letter US state code (e.g. CA, NY, TX)
    """
    state = state.strip().upper()
    if len(state) != 2 or not state.isalpha():
        return "Error: state must be a two-letter US state code, e.g. 'CA'."

    url = f"{NWS_API_BASE}/alerts/active/area/{state}"
    data = await make_nws_request(url)

    if not data:
        return "Error: no response from the National Weather Service API."
    if "error" in data:
        return f"Error: {data['error']}"

    features = data.get("features", [])
    if not features:
        return f"No active weather alerts for {state}."

    alerts = [format_alert(feature) for feature in features]
    return "\n---\n".join(alerts)


@mcp.tool(annotations=READ_ONLY_ANNOTATIONS)
async def get_forecast(latitude: float, longitude: float) -> str:
    """Get weather forecast for a location.

    Args:
        latitude: Latitude of the location (e.g. 37.7749 for San Francisco)
        longitude: Longitude of the location (e.g. -122.4194 for San Francisco)
    """
    if not (-90 <= latitude <= 90) or not (-180 <= longitude <= 180):
        return "Error: latitude must be between -90 and 90 and longitude between -180 and 180."

    # First get the forecast grid endpoint for this point.
    points_url = f"{NWS_API_BASE}/points/{latitude},{longitude}"
    points_data = await make_nws_request(points_url)

    if not points_data:
        return "Error: no response from the National Weather Service API."
    if "error" in points_data:
        return f"Error: {points_data['error']}"

    # Fetch the detailed 7-day forecast.
    forecast_url = points_data["properties"]["forecast"]
    forecast_data = await make_nws_request(forecast_url)

    if not forecast_data:
        return "Error: no response from the National Weather Service API."
    if "error" in forecast_data:
        return f"Error: {forecast_data['error']}"

    periods = forecast_data["properties"]["periods"]
    forecasts = []
    for period in periods:
        forecast = f"""
{period['name']}:
Temperature: {period['temperature']}°{period['temperatureUnit']}
Wind: {period['windSpeed']} {period['windDirection']}
Forecast: {period['detailedForecast']}
"""
        forecasts.append(forecast)

    return "\n---\n".join(forecasts)


if __name__ == "__main__":
    # Initialize and run the server over stdio.
    mcp.run(transport="stdio")
