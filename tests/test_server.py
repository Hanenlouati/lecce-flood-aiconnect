"""The page, the MCP endpoint the chat calls, and its DNS-rebinding protection."""

import pytest
from starlette.testclient import TestClient

from lecce_flood import flood, method
from lecce_flood.server import create_app

HOST = "localhost:8000"
MCP_HEADERS = {"accept": "application/json, text/event-stream", "content-type": "application/json",
               "host": HOST, "origin": f"http://{HOST}"}


@pytest.fixture()
def client():
    with TestClient(create_app(), base_url=f"http://{HOST}") as c:
        yield c


def rpc(client, method_name, params=None, headers=MCP_HEADERS):
    body = {"jsonrpc": "2.0", "id": 1, "method": method_name, "params": params or {}}
    return client.post("/api/mcp", json=body, headers=headers)


def test_page_loads_the_chat(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "<aiconnect-chat" in r.text and 'mcp="/api/mcp"' in r.text


def test_health(client):
    assert client.get("/health").json() == {"status": "ok", "rows": 216, "topics": 10}


def test_every_tool_argument_is_described(client):
    tools = rpc(client, "tools/list").json()["result"]["tools"]
    for tool in tools:
        for name, prop in tool["inputSchema"]["properties"].items():
            assert prop.get("description"), f"{tool['name']}.{name}"


def test_an_unfiltered_call_is_capped(client):
    text = rpc(client, "tools/call", {"name": "flood_metrics", "arguments": {}}).json()["result"]["content"][0]["text"]
    assert "Showing the first 120 of 216 rows" in text and len(text.encode()) < 20_000


def test_lists_two_read_only_tools(client):
    r = rpc(client, "tools/list")
    assert r.status_code == 200
    tools = {t["name"]: t for t in r.json()["result"]["tools"]}
    assert set(tools) == {"flood_metrics", "explain_method"}
    assert all(t["annotations"]["readOnlyHint"] is True for t in tools.values())


def test_flood_metrics_returns_the_models_numbers(client):
    args = {"area": "Lecce coast (whole domain)", "return_period_years": 100, "scenario": "SSP5-8.5", "year": 2080}
    r = rpc(client, "tools/call", {"name": "flood_metrics", "arguments": args})
    text = r.json()["result"]["content"][0]["text"]
    (row,) = flood.query(**args)
    assert f"{row.flooded_area_km2}" in text and "[Lecce flood model]" in text


def test_flood_metrics_rejects_an_unknown_area(client):
    r = rpc(client, "tools/call", {"name": "flood_metrics", "arguments": {"area": "Venice"}})
    assert r.json()["result"]["isError"] is True


def test_explain_method_quotes_the_equations(client):
    r = rpc(client, "tools/call", {"name": "explain_method", "arguments": {"topic": "attenuation"}})
    text = r.json()["result"]["content"][0]["text"]
    assert "Equations (quote exactly):" in text
    assert text == method.as_text("attenuation")


@pytest.mark.parametrize("bad", [{"host": "evil.example"}, {"origin": "http://evil.example"}])
def test_other_hosts_and_origins_are_refused(client, bad):
    r = rpc(client, "tools/list", headers={**MCP_HEADERS, **bad})
    assert r.status_code in (403, 421)
    assert '"result"' not in r.text
