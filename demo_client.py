"""Demo client: proves an AI-style tool call works end to end.

Starts server.py over stdio, lists its tools, then calls:
  - get_alerts(state="CA")
  - get_forecast(latitude=37.7749, longitude=-122.4194)  # San Francisco, CA

Run:  .venv/bin/python demo_client.py
"""

import asyncio
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = Path(__file__).resolve().parent
# Prefer the project's virtualenv Python (where `mcp` is installed).
VENV_PYTHON = HERE / ".venv" / "bin" / "python"
SERVER_PYTHON = str(VENV_PYTHON) if VENV_PYTHON.exists() else sys.executable


async def main() -> None:
    server_params = StdioServerParameters(
        command=SERVER_PYTHON,
        args=[str(HERE / "server.py")],
        # Pass the full environment through: the MCP client otherwise
        # spawns the server with only a small allow-list of variables,
        # which would drop proxy / TLS-bundle settings the server needs
        # to reach api.weather.gov from this machine.
        env=dict(os.environ),
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            # 1. Handshake
            await session.initialize()

            # 2. List tools
            tools = await session.list_tools()
            print("Tools exposed by the server:")
            for tool in tools.tools:
                print(f"  - {tool.name}: {tool.description}")
            print()

            # 3. Call get_alerts for California
            print("Calling get_alerts(state='CA') ...")
            alerts = await session.call_tool("get_alerts", {"state": "CA"})
            print(alerts.content[0].text.strip()[:2000])
            print()

            # 4. Call get_forecast for San Francisco
            print("Calling get_forecast(latitude=37.7749, longitude=-122.4194) ...")
            forecast = await session.call_tool(
                "get_forecast",
                {"latitude": 37.7749, "longitude": -122.4194},
            )
            print(forecast.content[0].text.strip()[:3000])


if __name__ == "__main__":
    asyncio.run(main())
