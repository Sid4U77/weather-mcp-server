# Weather MCP Server

[![M8ven Score](https://m8ven.ai/badge/mcp/sid4u77-weather-mcp-server-33m3e2?v=531d67f602f31a705985ad65d034dc04)](https://m8ven.ai/mcp/sid4u77-weather-mcp-server-33m3e2?s=readme)

A small server that lets an AI assistant talk to the US National Weather Service. Instead of the AI guessing the weather, it calls real tools on this server and gets live data back — the same pattern used by production MCP servers.

## What it does

- **`get_alerts(state)`** — active weather alerts for a US state, e.g. `CA`.
- **`get_forecast(latitude, longitude)`** — 7-day forecast for any point in the US, e.g. San Francisco at `37.7749, -122.4194`.

## Tech stack

- Python 3.12
- Official Python MCP SDK (`mcp`, `FastMCP`) — stdio transport
- `httpx` — async HTTP client for the National Weather Service API (`api.weather.gov`, free, no key needed)

## Setup

```bash
cd ai-projects/mcp-server
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Run

Demo client (starts the server over stdio, lists its tools, and calls both tools with real data):

```bash
.venv/bin/python demo_client.py
```

Run the server on its own (it speaks MCP over stdio, so it just waits for a client):

```bash
.venv/bin/python server.py
```

## How it works

1. The client starts `server.py` as a subprocess and talks to it over stdin/stdout using the MCP protocol (JSON-RPC).
2. It handshakes (`initialize`), asks what tools exist (`tools/list`), then calls them (`tools/call`).
3. The server fetches live data from `api.weather.gov` and returns it as text the AI can read.

If the weather API can't be reached (no internet, service down), the tools return a clear error message instead of fake weather data.

Note: `demo_client.py` passes the full environment through to the server subprocess, because the MCP client otherwise spawns it with only a small allow-list of variables — proxy and TLS-bundle settings needed to reach `api.weather.gov` from some machines would otherwise be dropped.

## HTTP wrapper

`backend/` exposes the same two live tools over plain HTTP with
FastAPI + uvicorn, so any HTTP client can use them without speaking
MCP. It awaits the real tool functions from `server.py`
(`get_alerts` / `get_forecast`) — no logic is re-implemented.

```bash
cd mcp-server
# Install the project deps (mcp, httpx) plus the backend deps:
.venv/bin/pip install -r requirements.txt -r backend/requirements.txt

# Start the server
.venv/bin/uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

Endpoints:

| Endpoint | What it does |
|---|---|
| `GET /health` | Status and data source (api.weather.gov, live, no key) |
| `GET /alerts?state=CA` | Active weather alerts for a US state (same data as the `get_alerts` MCP tool) |
| `GET /forecast?lat=37.7749&lon=-122.4194` | 7-day forecast for a lat/lon point (same data as the `get_forecast` MCP tool) |

```bash
curl 'http://127.0.0.1:8000/alerts?state=CA'
curl 'http://127.0.0.1:8000/forecast?lat=37.7749&lon=-122.4194'
```

Honest limits: this is a thin wrapper, so it inherits the tools'
limits — it needs network access to `api.weather.gov` (free, no key),
forecasts only work for points inside the US, and when the NWS API
can't be reached the endpoints return the tools' plain-text error
instead of weather data. An invalid state code returns the NWS 404
error text, not an HTTP error status.

## Files

- `server.py` — the MCP server (the two tools)
- `demo_client.py` — minimal client proving the tools work end to end
- `requirements.txt` — dependencies
- `README.md` — this file
