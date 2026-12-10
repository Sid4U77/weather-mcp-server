# Weather MCP Server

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

## Files

- `server.py` — the MCP server (the two tools)
- `demo_client.py` — minimal client proving the tools work end to end
- `requirements.txt` — dependencies
- `README.md` — this file
