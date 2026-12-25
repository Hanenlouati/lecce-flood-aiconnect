# Lecce coastal flooding, on your own AI account

A small site where anyone can ask about storm flooding on the Lecce coast (Puglia, Italy) and get answers from a real flood model, not from the model's memory. The chat is [TensorPass AI Connect](https://github.com/tensorpass/aiconnect): it runs on the visitor's own ChatGPT, Claude or Gemini account through AI Wallet, so the site holds no API key and pays nothing per answer. The data comes from a **Python MCP server** that serves my flood-model results and the model's equations.

## What you can ask

- "How large is the flooded area for a 100-year storm in 2080 under SSP5-8.5?"
- "Which area has the deepest flooding in 2060?"
- "How does the model reduce the water level inland?"
- "How much does flooding grow from 2020 to 2080 under SSP2-4.5?"

The visitor's model calls two read-only tools:

| Tool | What it returns |
| --- | --- |
| `flood_metrics` | Flooded area (km²), mean and max depth (m) and volume (million m³) for the whole coast or one of 8 areas, by storm return period (10/50/100-year), scenario (SSP2-4.5, SSP5-8.5) and year (2020–2080). 216 rows; at most 120 per call. |
| `explain_method` | The model's equations and parameters, word for word from its repository, for 10 topics (connectivity, friction, attenuation, the k coefficient, scenarios, terrain…). |

The system prompt asks the model to use only tool results, give every number with its year, scenario and storm, never add overlapping areas up, quote equations exactly, cite `[Lecce flood model]`, and say what is missing instead of guessing (for example, years after 2080).

## How it works

```
Browser page  ──(AI Wallet)──►  visitor's own AI account (ChatGPT / Claude / Gemini)
    │  <aiconnect-chat mcp="/api/mcp">
    └──────────── tool calls ──►  /api/mcp  (this Python server: flood_metrics, explain_method)
```

- `static/index.html`: the page. One script tag from jsDelivr adds `<aiconnect-chat>`.
- `src/lecce_flood/server.py`: one Starlette app on one origin. It serves the page at `/` and the MCP server at `/api/mcp`, built with the official MCP Python SDK. It answers statelessly over Streamable HTTP with JSON responses.
- **DNS-rebinding protection:** the MCP endpoint accepts only this site's own `Host` and `Origin` (403 otherwise). Add your domain with `ALLOWED_HOSTS` / `ALLOWED_ORIGINS` when you deploy.
- Both tools are marked `readOnlyHint`, so AI Connect runs them without an approval card.
- `src/lecce_flood/flood.py`, `method.py` and `data/` are copied from my [coastal-risk-assistant](https://github.com/Hanenlouati/coastal-risk-assistant), a full LLM agent over the same results plus the IPCC reports and research papers (hybrid RAG, evaluation on 104 held-out questions, deployed on AWS).

## Run it

You need [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run lecce-flood          # http://localhost:8000
```

Open http://localhost:8000 in Chrome, Edge, Brave, Opera or Firefox with [AI Wallet](https://chromewebstore.google.com/detail/ai-wallet/gkmgamdkmlidbjfmheeghkcjdofdafge) installed and an AI account connected in it, then ask a question. Without the wallet, the chat offers to install it or to sign in with OpenRouter.

Settings (environment variables): `PORT` (default 8000), `HOST` (default 127.0.0.1), `ALLOWED_HOSTS` and `ALLOWED_ORIGINS` (comma separated, for a public domain).

## Tests

```bash
uv run pytest
```

### Checked with AI Connect's own MCP checker

The server passes `mcp-check` from AI Connect's `aiconnect-mcp-tools` skill with **0 design findings and 5/5 realistic calls as expected** (`mcp-calls.json`: exact rows, a multi-area query, an unknown area and an unknown topic refused):

```bash
uv run lecce-flood &                     # http://localhost:8000
node <aiconnect>/integrations/claude-code/skills/aiconnect-mcp-tools/scripts/mcp-check.mjs \
  --url http://localhost:8000/api/mcp --calls mcp-calls.json
```

The first run found 7 things, all fixed: every tool argument now has a description, `explain_method.topic` is an enum of the 10 topics, and an unfiltered `flood_metrics` call returns at most 120 rows (under 20 KB) and says how to narrow it.

The tests check the page, the health endpoint, the tool list and read-only annotations, the numbers returned against the data table, an unknown area being refused, the equations being returned word for word, and requests from another `Host` or `Origin` getting 403.

## About the data

The results come from my coastal-flooding model of the Lecce coast (v2): a connected bathtub on a 1 m terrain model, where the water level drops with friction distance from the shore (k = 0.005, Manning roughness by land cover). It uses extreme sea levels only (10-, 50- and 100-year return levels from AdriaClimPlus projections, SSP2-4.5 and SSP5-8.5, 2020–2080), with vertical land movement included. It is a screening model, not an official hazard map.
