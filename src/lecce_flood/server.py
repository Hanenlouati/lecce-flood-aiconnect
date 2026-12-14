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

import uvicorn
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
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

@server.tool(annotations=ToolAnnotations(title="Lecce flood results", readOnlyHint=True, openWorldHint=False))
def flood_metrics(area: flood.Area | None = None, return_period_years: flood.ReturnPeriod | None = None,
                  scenario: flood.Scenario | None = None, year: flood.Year | None = None) -> str:
    """Storm-flood results for the Lecce coast (Italy): flooded area (km2), mean and max depth (m), volume
    (million m3), for the whole coast or one of 8 areas, by storm return period (10/50/100-year), SSP scenario and
    year (2020, 2040, 2060, 2080). Areas overlap slightly: never add them up; use the whole-coast row. Leave a filter
    empty to get all matching rows."""
    return flood.as_text(flood.query(area, return_period_years, scenario, year))


@server.tool(annotations=ToolAnnotations(title="Flood model equations", readOnlyHint=True, openWorldHint=False))
def explain_method(topic: str) -> str:
    """Equations and parameters of the Lecce flood model (v2, the version behind flood_metrics), word for word from
    its repository, with the meaning, unit and value of each parameter and the section to cite. One topic per call:
    overview, sea_level, candidate_cells, connectivity, friction, attenuation, k_coefficient, sensitivity,
    scenarios, terrain. An unknown topic returns the list of topics."""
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
