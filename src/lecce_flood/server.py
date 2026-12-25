"""Serves the page and the Lecce flood MCP server at /api/mcp, on one origin, the way a real site serves its tools.

The chat on the page (TensorPass AI Connect) runs on the visitor's own AI account through AI Wallet. The model
reads this site's tools from /api/mcp and calls them from the page; this server only answers tool calls, so it
holds no AI provider key and pays nothing per answer.

    uv run lecce-flood                # http://localhost:8000
    PORT=8080 ALLOWED_HOSTS="example.org" uv run lecce-flood

The MCP endpoint answers statelessly over Streamable HTTP with JSON responses. Its DNS-rebinding protection only
accepts the Host and Origin values listed in ALLOWED_HOSTS / ALLOWED_ORIGINS (comma separated); localhost on the
chosen port is always allowed.
"""
import os
from pathlib import Path
from typing import Annotated, Literal

import uvicorn
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import Field
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse

from lecce_flood import flood, method

PAGE = Path(__file__).resolve().parents[2] / "static" / "index.html"
PORT = int(os.getenv("PORT", "8000"))

server = MCPServer(
    name="lecce-flood",
    title="Lecce coastal flooding",
    version="0.1.0",
    instructions=("Storm-flood results for the Lecce coast (Italy) from an attenuated-bathtub model, and the model's "
                  "equations. Cite results as [Lecce flood model] and equations as [Lecce flood model, method]."),
)

MAX_ROWS = 120  # keeps a result under ~20 KB, the size a model reads well
Topic = Literal[tuple(method.topic_ids())]


@server.tool(annotations=ToolAnnotations(title="Lecce flood results", readOnlyHint=True, openWorldHint=False))
def flood_metrics(
    area: Annotated[flood.Area | None, Field(description="One of 8 coastal areas, or the whole coast. Empty = all.")] = None,
    return_period_years: Annotated[flood.ReturnPeriod | None, Field(
        description="Storm return period in years: 10, 50 or 100. Empty = all.")] = None,
    scenario: Annotated[flood.Scenario | None, Field(description="Climate scenario: SSP2-4.5 or SSP5-8.5. Empty = all.")] = None,
    year: Annotated[flood.Year | None, Field(description="Projection year: 2020, 2040, 2060 or 2080. Empty = all.")] = None,
) -> str:
    """Storm-flood results for the Lecce coast (Italy): flooded area (km2), mean and max depth (m), volume
    (million m3), for the whole coast or one of 8 areas, by storm return period (10/50/100-year), SSP scenario and
    year (2020, 2040, 2060, 2080). Areas overlap slightly: never add them up; use the whole-coast row. Give as many
    filters as the question allows; at most 120 rows are returned."""
    found = flood.query(area, return_period_years, scenario, year)
    if len(found) > MAX_ROWS:
        return (flood.as_text(found[:MAX_ROWS]) + f"\n\nShowing the first {MAX_ROWS} of {len(found)} rows: "
                "add filters (area, return_period_years, scenario, year) to get the rest.")
    return flood.as_text(found)


@server.tool(annotations=ToolAnnotations(title="Flood model equations", readOnlyHint=True, openWorldHint=False))
def explain_method(
    topic: Annotated[Topic, Field(description="The part of the method to explain; overview gives the whole picture.")],
) -> str:
    """Equations and parameters of the Lecce flood model (v2, the version behind flood_metrics), word for word from
    its repository, with the meaning, unit and value of each parameter and the section to cite. One topic per call."""
    return method.as_text(topic)


def _csv_env(name: str) -> list[str]:
    return [v.strip() for v in os.getenv(name, "").split(",") if v.strip()]


def security() -> TransportSecuritySettings:
    """Only this site's own Host and Origin reach the MCP server (DNS-rebinding protection)."""
    hosts = [f"localhost:{PORT}", f"127.0.0.1:{PORT}", *_csv_env("ALLOWED_HOSTS")]
    origins = [f"http://{h}" for h in hosts] + [f"https://{h}" for h in hosts] + _csv_env("ALLOWED_ORIGINS")
    return TransportSecuritySettings(allowed_hosts=hosts, allowed_origins=origins)


def create_app():
    app = server.streamable_http_app(streamable_http_path="/api/mcp", json_response=True, stateless_http=True,
                                     transport_security=security())

    async def page(_: Request) -> FileResponse:
        return FileResponse(PAGE, media_type="text/html; charset=utf-8")

    async def health(_: Request) -> JSONResponse:
        return JSONResponse({"status": "ok", "rows": len(flood.rows()), "topics": len(method.topic_ids())})

    app.add_route("/", page, methods=["GET"])
    app.add_route("/health", health, methods=["GET"])
    return app


app = create_app()


def main() -> None:
    uvicorn.run("lecce_flood.server:app", host=os.getenv("HOST", "127.0.0.1"), port=PORT)


if __name__ == "__main__":
    main()
